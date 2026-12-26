"""Pipeline after successful crawl: critical tasks + RAG + report + notify."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import pandas as pd

import db
import export
import filters_tasks
import notifications
import notify_channels
import rag_export
import scoring


CRITICAL_FILTERS = ("http_4xx", "missing_title", "missing_h1", "thin_content")


def run_post_crawl(
    project_id: int,
    pages: list[dict],
    stats: Optional[dict] = None,
    job_id: str = "",
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "tasks_created": 0,
        "rag": None,
        "report_path": None,
        "telegram": None,
        "email": None,
        "health": None,
    }
    if not pages:
        return result

    pages_df = pd.DataFrame(pages)
    projects = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    project = projects[0] if projects else {"id": project_id, "name": str(project_id), "domain": ""}

    # 1) critical tasks
    existing = db.records(project_id, "task")
    created = 0
    for fk in CRITICAL_FILTERS:
        created += filters_tasks.create_tasks_from_filter(
            project_id, pages_df, fk, db.add_record, existing, limit=30
        )
        existing = db.records(project_id, "task")
    result["tasks_created"] = created

    # 2) ensure crawl snapshot exists for RAG (best-effort)
    snaps = db.query(
        "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
        (project_id,),
    )
    if not any(s.get("kind") == "crawl" for s in snaps):
        db.save_snapshot(
            project_id,
            f"crawl:auto:{job_id or 'job'}",
            "crawl",
            pages_df,
            f"auto:{job_id}",
        )
        snaps = db.query(
            "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
            (project_id,),
        )

    # 3) RAG package
    out_dir = db.DATA / "exports" / f"project_{project_id}"
    try:
        manifest = rag_export.build_rag_package(
            project, db.load_snapshot, snaps, db.records, out_dir
        )
        result["rag"] = manifest
        # optional local vectors
        try:
            import rag_vector

            result["vectors"] = rag_vector.build_vectors(out_dir, mode="local_hash")
        except Exception as e:
            result["vectors_error"] = str(e)
    except Exception as e:
        result["rag_error"] = str(e)

    # 4) managerial word report
    health = scoring.score_from_crawl(pages_df)
    result["health"] = {"score": health.get("score"), "label": health.get("label")}
    issues = None
    try:
        import analyze

        tables = analyze.analyze(pages_df, "crawl")
        issues = tables.get("موارد بررسی")
    except Exception:
        pass
    try:
        blob = export.managerial_word(
            project.get("name") or "",
            project.get("domain") or "",
            health,
            pages_df,
            issues,
            stats=stats or {},
        )
        report_dir = db.DATA / "exports" / f"project_{project_id}"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / f"report_{job_id or 'latest'}.docx"
        report_path.write_bytes(blob)
        result["report_path"] = str(report_path)
    except Exception as e:
        result["report_error"] = str(e)

    # 5) in-app notification
    score = result["health"].get("score")
    notifications.add(
        project_id,
        "پایان خزش — اتوماسیون انجام شد",
        f"تسک‌های جدید: {created} · امتیاز: {score} · job={job_id}",
        "success",
    )

    # 6) Telegram + Email
    host = (stats or {}).get("host") or project.get("domain") or ""
    pages_n = (stats or {}).get("pages") or len(pages_df)
    # build 3 action lines from pages
    actions = []
    try:
        if "status" in pages_df.columns:
            bad = pages_df[pd.to_numeric(pages_df["status"], errors="coerce") >= 400]
            if len(bad):
                actions.append(f"۱) رفع {len(bad)} URL با وضعیت ۴xx/۵xx")
        if "title" in pages_df.columns:
            mt = pages_df[pages_df["title"].astype(str).str.strip().isin(["", "nan"])]
            if len(mt):
                actions.append(f"۲) نوشتن title برای {len(mt)} صفحه")
        if not actions:
            actions.append("۱) بررسی گزارش مدیریتی تازه‌ساخته")
        if len(actions) < 3:
            actions.append(f"{len(actions)+1}) مرور تسک‌های جدید در اپ")
        if len(actions) < 3:
            actions.append(f"{len(actions)+1}) ساخت/بررسی بسته RAG")
    except Exception:
        actions = ["۱) بررسی نتایج خزش در اپ"]
    actions_txt = "\n".join(actions[:3])
    text = (
        f"SEO Data Studio\n"
        f"خزش تمام شد\n"
        f"پروژه: {project.get('name')}\n"
        f"میزبان: {host}\n"
        f"صفحات: {pages_n}\n"
        f"امتیاز سلامت: {score}\n"
        f"تسک بحرانی جدید: {created}\n"
        f"Job: {job_id}\n\n"
        f"سه اقدام پیشنهادی:\n{actions_txt}"
    )
    result["telegram"] = notify_channels.send_telegram(text)

    rows = [
        ("پروژه", str(project.get("name"))),
        ("دامنه/هاست", str(host)),
        ("صفحات", str(pages_n)),
        ("امتیاز سلامت", str(score)),
        ("تسک‌های بحرانی", str(created)),
        ("Job", str(job_id)),
        ("گزارش", result.get("report_path") or "—"),
    ]
    attachments = []
    if result.get("report_path"):
        attachments.append(Path(result["report_path"]))
    result["email"] = notify_channels.send_email(
        subject=f"[SEO Data Studio] پایان خزش — {project.get('name')}",
        title="خزش با موفقیت تمام شد",
        intro="خلاصه اجرای خودکار بعد از خزش: تسک‌های بحرانی، بسته RAG و گزارش مدیریتی.",
        rows=rows,
        attachments=attachments,
    )
    return result

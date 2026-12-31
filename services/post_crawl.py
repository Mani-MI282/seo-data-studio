"""Pipeline after successful crawl: tasks + RAG + report + email only."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import pandas as pd

import domain.decisions as decisions
import domain.filters_tasks as filters_tasks
import domain.scoring as scoring
import domain.war_log as war_log
import services.db as db
import services.export as export
import services.notifications as notifications
import services.notify_channels as notify_channels
import services.rag.rag_export as rag_export

CRITICAL_FILTERS = ("http_4xx", "missing_title", "missing_h1", "thin_content")


def run_post_crawl(
    project_id: int, pages: list[dict], stats: Optional[dict] = None, job_id: str = ""
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "tasks_created": 0,
        "rag": None,
        "report_path": None,
        "email": None,
        "health": None,
        "plan": None,
    }
    if not pages:
        return result
    pages_df = pd.DataFrame(pages)
    projects = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    project = projects[0] if projects else {"id": project_id, "name": str(project_id), "domain": ""}

    existing = db.records(project_id, "task")
    created = 0
    for fk in CRITICAL_FILTERS:
        created += filters_tasks.create_tasks_from_filter(project_id, pages_df, fk, db.add_record, existing, limit=30)
        existing = db.records(project_id, "task")
    result["tasks_created"] = created

    snaps = db.query(
        "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
        (project_id,),
    )
    if not any(s.get("kind") == "crawl" for s in snaps):
        db.save_snapshot(project_id, f"crawl:auto:{job_id or 'job'}", "crawl", pages_df, f"auto:{job_id}")
        snaps = db.query(
            "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
            (project_id,),
        )

    out_dir = db.DATA / "exports" / f"project_{project_id}"
    try:
        manifest = rag_export.build_rag_package(project, db.load_snapshot, snaps, db.records, out_dir)
        result["rag"] = manifest
        try:
            import services.rag.rag_vector as rag_vector

            result["vectors"] = rag_vector.build_vectors(out_dir, mode="local_hash")
        except Exception as e:
            result["vectors_error"] = str(e)
    except Exception as e:
        result["rag_error"] = str(e)

    health = scoring.score_from_crawl(pages_df)
    result["health"] = {"score": health.get("score"), "label": health.get("label")}
    plan = decisions.build_weekly_plan(pages_df, open_tasks=len(db.records(project_id, "task")))
    result["plan"] = plan

    issues = None
    try:
        import services.analyze as analyze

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
        out_dir.mkdir(parents=True, exist_ok=True)
        report_path = out_dir / f"report_{job_id or 'latest'}.docx"
        report_path.write_bytes(blob)
        result["report_path"] = str(report_path)
    except Exception as e:
        result["report_error"] = str(e)

    score = result["health"].get("score")
    war_log.add_entry(
        project_id,
        f"خزش {job_id or ''}".strip(),
        f"صفحات={len(pages_df)} امتیاز={score} تسک_جدید={created}",
        db.add_record,
    )
    notifications.add(
        project_id,
        "پایان خزش — اتوماسیون",
        f"تسک جدید: {created} · امتیاز: {score} · job={job_id}",
        "success",
    )

    # threshold: email if settings say so
    s = notify_channels.load_settings()
    min_score = float(s.get("email_min_score") or 0)
    min_4xx = int(s.get("email_min_4xx") or 0)
    n4 = 0
    if "status" in pages_df.columns:
        n4 = int((pd.to_numeric(pages_df["status"], errors="coerce") >= 400).sum())
    should = True
    if min_score > 0 and score is not None and float(score) >= min_score and n4 < max(min_4xx, 1):
        # only skip if both healthy
        if n4 == 0 and float(score) >= min_score:
            should = min_score <= 0  # if threshold set high, still send when issues
    if min_4xx > 0 and n4 < min_4xx and (score is None or float(score or 0) >= (min_score or 0)):
        if min_score > 0 and score is not None and float(score) >= min_score:
            should = False

    host = (stats or {}).get("host") or project.get("domain") or ""
    actions = "\n".join(f"- {x}" for x in (plan.get("must") or [])[:3])
    rows = [
        ("پروژه", str(project.get("name"))),
        ("هاست", str(host)),
        ("صفحات", str(len(pages_df))),
        ("امتیاز", str(score)),
        ("تسک بحرانی جدید", str(created)),
        ("۴xx", str(n4)),
        ("Job", str(job_id)),
        ("گزارش", result.get("report_path") or "—"),
        ("اقدامات", actions.replace("\n", " | ")),
    ]
    attachments = []
    if result.get("report_path"):
        attachments.append(Path(result["report_path"]))
    if should and s.get("enable_email", True):
        result["email"] = notify_channels.send_email(
            subject=f"[SEO Data Studio] کارهای انجام‌شده — {project.get('name')}",
            title="خلاصه کارهای خودکار بعد از خزش",
            intro="موارد زیر بعد از اتمام خزش انجام شد. تلگرام غیرفعال است؛ فقط ایمیل.",
            rows=rows,
            attachments=attachments,
        )
    else:
        result["email"] = {"ok": False, "skipped": True, "reason": "threshold or disabled"}
    return result

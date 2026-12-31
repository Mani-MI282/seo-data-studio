"""Build project-scoped RAG / proposal package from DB snapshots and records."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import domain.scoring as scoring


def rag_dir(data_root: Path, project_id: int) -> Path:
    """Where a project's RAG package lives: data/rag/<project_id>/chunks.jsonl."""
    return Path(data_root) / "rag" / str(int(project_id))


def _chunk(project_id: int, typ: str, text: str, **meta) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "type": typ,
        "text": text.strip(),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        **meta,
    }


def build_rag_package(
    project: dict,
    load_snapshot: Callable,
    snaps: list[dict],
    records_fn: Callable,
    export_dir: Path,
) -> dict[str, Any]:
    """
    Write:
      export_dir/manifest.json
      export_dir/summary.md
      export_dir/chunks.jsonl
    Source of truth remains SQLite; this is a derived package for RAG/proposal.
    """
    export_dir.mkdir(parents=True, exist_ok=True)
    pid = project["id"]
    chunks: list[dict] = []

    chunks.append(
        _chunk(
            pid,
            "project",
            f"پروژه: {project.get('name')} دامنه: {project.get('domain')} مشتری: {project.get('client')}",
            name=project.get("name"),
            domain=project.get("domain"),
        )
    )

    crawl_snaps = [s for s in snaps if s.get("kind") == "crawl"]
    health = None
    pages_df = None
    if crawl_snaps:
        latest = crawl_snaps[0]
        pages_df = load_snapshot(latest["id"])
        health = scoring.score_from_crawl(pages_df)
        chunks.append(
            _chunk(
                pid,
                "health",
                f"امتیاز سلامت: {health.get('score')} برچسب: {health.get('label')} صفحات: {health.get('pages')} فرمول: {health.get('formula')}",
                snapshot_id=latest["id"],
            )
        )
        for ded in (health.get("deductions") or [])[:40]:
            chunks.append(
                _chunk(
                    pid,
                    "issue_summary",
                    f"[{ded.get('section')}] {ded.get('reason')} کسر {ded.get('penalty')}",
                    snapshot_id=latest["id"],
                )
            )
        # page-level chunks (capped)
        for _, row in pages_df.head(200).iterrows():
            url = str(row.get("url") or "")
            text = (
                f"URL: {url}\nstatus: {row.get('status')}\n"
                f"title: {row.get('title')}\nmeta: {row.get('meta')}\n"
                f"h1: {row.get('h1')}\nwords: {row.get('word_count')}\n"
                f"canonical: {row.get('canonical')}"
            )
            chunks.append(_chunk(pid, "page", text, url=url, snapshot_id=latest["id"]))

    for kind in ("task", "note", "knowledge", "brief"):
        for r in records_fn(pid, kind)[:100]:
            chunks.append(
                _chunk(
                    pid,
                    kind,
                    f"{r.get('title','')}\n{r.get('text','')}\nurl={r.get('url','')} status={r.get('status','')}",
                    url=r.get("url"),
                    record_id=r.get("id"),
                )
            )

    # files
    jsonl_path = export_dir / "chunks.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    summary_lines = [
        f"# بسته RAG / پروپوزال — {project.get('name')}",
        "",
        f"- دامنه: {project.get('domain')}",
        f"- تاریخ ساخت: {datetime.now().isoformat(timespec='seconds')}",
        f"- تعداد chunk: {len(chunks)}",
        f"- امتیاز سلامت: {health.get('score') if health else '—'}",
        f"- برچسب: {health.get('label') if health else '—'}",
        "",
        "## توجه",
        "این بسته مشتق از دیتابیس است. منبع حقیقت SQLite پروژه است.",
        "برای RAG فقط chunkهای همین project_id را بازیابی کنید.",
        "",
    ]
    (export_dir / "summary.md").write_text("\n".join(summary_lines), encoding="utf-8")

    manifest = {
        "project_id": pid,
        "project_name": project.get("name"),
        "domain": project.get("domain"),
        "created": datetime.now().isoformat(timespec="seconds"),
        "chunks": len(chunks),
        "health": health,
        "files": ["summary.md", "chunks.jsonl", "manifest.json"],
    }
    (export_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest

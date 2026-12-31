"""Metrics-only dashboard numbers. No AI, no charts, no free text."""

from __future__ import annotations

from services import db


def metrics(project_id: int) -> dict:
    snap = db.query(
        "SELECT id, created FROM snapshots WHERE project=? AND kind='crawl' ORDER BY id DESC LIMIT 1",
        (project_id,),
    )
    if not snap:
        urls = http_4xx = last = None  # no crawl yet: show "not evaluable", not 0
    else:
        df = db.load_snapshot(snap[0]["id"])
        urls = int(len(df))
        if "status" in df.columns:
            http_4xx = int((df["status"].astype(str).str.match(r"^4\d\d").sum()))
        else:
            http_4xx = None
        last = snap[0]["created"]
    open_tasks = sum(1 for t in db.records(project_id, "task") if str(t.get("status", "جدید")) != "بسته")
    return {"urls": urls, "http_4xx": http_4xx, "open_tasks": open_tasks, "last_crawl": last}

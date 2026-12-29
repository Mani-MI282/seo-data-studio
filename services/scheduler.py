"""Lightweight crawl schedules stored in data/schedules.json (checked on UI load)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent / "data"
ROOT.mkdir(exist_ok=True)
FILE = ROOT / "schedules.json"


def _load() -> list[dict]:
    if not FILE.exists():
        return []
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(items: list[dict]) -> None:
    FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def list_schedules(project_id: Optional[int] = None) -> list[dict]:
    items = _load()
    if project_id is None:
        return items
    return [x for x in items if x.get("project_id") == project_id]


def upsert(project_id: int, start_url: str, cadence: str = "weekly", max_pages: int = 30, enabled: bool = True) -> dict:
    items = _load()
    items = [x for x in items if not (x.get("project_id") == project_id and x.get("start_url") == start_url)]
    now = datetime.now()
    if cadence == "daily":
        nxt = now + timedelta(days=1)
    elif cadence == "monthly":
        nxt = now + timedelta(days=30)
    else:
        nxt = now + timedelta(days=7)
    row = {
        "project_id": project_id,
        "start_url": start_url,
        "cadence": cadence,
        "max_pages": max_pages,
        "enabled": enabled,
        "next_run": nxt.isoformat(timespec="seconds"),
        "last_run": None,
        "created": now.isoformat(timespec="seconds"),
    }
    items.append(row)
    _save(items)
    return row


def due_schedules(now: Optional[datetime] = None) -> list[dict]:
    now = now or datetime.now()
    due = []
    for s in _load():
        if not s.get("enabled"):
            continue
        try:
            nxt = datetime.fromisoformat(s["next_run"])
        except Exception:
            continue
        if nxt <= now:
            due.append(s)
    return due


def mark_ran(project_id: int, start_url: str) -> None:
    items = _load()
    now = datetime.now()
    for s in items:
        if s.get("project_id") == project_id and s.get("start_url") == start_url:
            s["last_run"] = now.isoformat(timespec="seconds")
            cad = s.get("cadence") or "weekly"
            if cad == "daily":
                s["next_run"] = (now + timedelta(days=1)).isoformat(timespec="seconds")
            elif cad == "monthly":
                s["next_run"] = (now + timedelta(days=30)).isoformat(timespec="seconds")
            else:
                s["next_run"] = (now + timedelta(days=7)).isoformat(timespec="seconds")
    _save(items)

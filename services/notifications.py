"""Simple in-app notifications persisted under data/notifications.json."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent / "data"
ROOT.mkdir(exist_ok=True)
FILE = ROOT / "notifications.json"


def _load() -> list[dict]:
    if not FILE.exists():
        return []
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(items: list[dict]) -> None:
    FILE.write_text(json.dumps(items[-200:], ensure_ascii=False, indent=2), encoding="utf-8")


def add(project_id: int | None, title: str, body: str = "", level: str = "info") -> dict:
    items = _load()
    item = {
        "id": uuid.uuid4().hex[:10],
        "project_id": project_id,
        "title": title,
        "body": body,
        "level": level,
        "read": False,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    items.append(item)
    _save(items)
    return item


def list_for(project_id: int | None = None, unread_only: bool = False) -> list[dict]:
    items = _load()
    out = []
    for it in reversed(items):
        if project_id is not None and it.get("project_id") not in (project_id, None):
            continue
        if unread_only and it.get("read"):
            continue
        out.append(it)
    return out


def mark_read(nid: str) -> None:
    items = _load()
    for it in items:
        if it.get("id") == nid:
            it["read"] = True
    _save(items)


def mark_all_read(project_id: int | None = None) -> None:
    items = _load()
    for it in items:
        if project_id is None or it.get("project_id") in (project_id, None):
            it["read"] = True
    _save(items)

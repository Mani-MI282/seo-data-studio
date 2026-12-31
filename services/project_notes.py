"""Project-level notes with tags (not tied to one URL). Stored as records of kind 'project_note'."""

from __future__ import annotations

import re

from services import db

KIND = "project_note"
MAX_TEXT = 4000
MAX_TAGS = 10
MAX_TAG_LEN = 30


def parse_tags(raw: str | list | None) -> list[str]:
    """Split a comma or Persian comma (،) separated string. Lowercase Latin, trims spaces,
    drops empty and duplicate tags, keeps order."""
    items = re.split(r"[,،]", raw) if isinstance(raw, str) else list(raw or [])
    out: list[str] = []
    for item in items:
        tag = re.sub(r"\s+", " ", str(item)).strip().lower()[:MAX_TAG_LEN]
        if tag and tag not in out:
            out.append(tag)
    if len(out) > MAX_TAGS:
        raise ValueError(f"حداکثر {MAX_TAGS} تگ برای هر یادداشت مجاز است.")
    return out


def add_note(project_id: int, text: str, tags: str | list | None = None) -> int:
    body = str(text or "").strip()
    if not body:
        raise ValueError("متن یادداشت را وارد کنید.")
    if len(body) > MAX_TEXT:
        raise ValueError(f"یادداشت بیش از {MAX_TEXT} نویسه است.")
    return db.add_record(project_id, KIND, {"text": body, "tags": parse_tags(tags)})


def list_notes(project_id: int, tag: str | None = None) -> list[dict]:
    rows = db.records(project_id, KIND)
    if tag:
        wanted = tag.strip().lower()
        rows = [r for r in rows if wanted in (r.get("tags") or [])]
    return rows


def all_tags(project_id: int) -> list[str]:
    seen: set[str] = set()
    for r in db.records(project_id, KIND):
        seen.update(r.get("tags") or [])
    return sorted(seen)


def delete_note(project_id: int, note_id: int) -> None:
    db.delete_record(project_id, KIND, note_id)

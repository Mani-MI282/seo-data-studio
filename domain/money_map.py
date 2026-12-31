"""URL value tags: money | support | dead | risk — stored as records."""

from __future__ import annotations

from typing import Callable

LABELS = {"money": "پولی", "support": "پشتیبان", "dead": "مرده", "risk": "ریسک"}


def set_tag(project_id: int, url: str, tag: str, add_record: Callable) -> None:
    if tag not in LABELS:
        tag = "support"
    add_record(project_id, "money_map", {"url": url, "tag": tag, "label": LABELS[tag]})


def as_dict(records_fn, project_id: int) -> dict:
    out = {}
    for r in records_fn(project_id, "money_map"):
        u = r.get("url")
        if u:
            out[u] = r.get("tag")
    return out

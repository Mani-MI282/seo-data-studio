"""Project war log entries stored as records kind=war_log."""

from __future__ import annotations

from typing import Callable


def add_entry(project_id: int, title: str, body: str, add_record: Callable) -> None:
    add_record(project_id, "war_log", {"title": title, "body": body})


def list_entries(records_fn, project_id: int, limit: int = 20):
    rows = records_fn(project_id, "war_log")
    return rows[:limit]

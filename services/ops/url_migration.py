"""URL migration map rows."""

from __future__ import annotations

from typing import Any

STATUSES = ["پیشنهادی", "در طراحی", "در کد", "روی سرور", "تأیید خزش"]


def make_row(source: str, target: str, code: int = 301, status: str = "پیشنهادی") -> dict[str, Any]:
    return {"source": source, "target": target, "code": code, "status": status}


def progress(rows: list[dict]) -> dict:
    if not rows:
        return {"total": 0, "done": 0, "percent": 0}
    done = sum(1 for r in rows if r.get("status") == "تأیید خزش")
    return {"total": len(rows), "done": done, "percent": int(100 * done / len(rows))}

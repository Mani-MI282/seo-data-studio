"""Developer SEO tickets from issues — Markdown/JSON export."""

from __future__ import annotations

import json
from typing import Any


def ticket_from_row(url: str, issue_type: str, priority: str = "بالا", acceptance: str = "") -> dict[str, Any]:
    return {
        "url": url,
        "type": issue_type,
        "priority": priority,
        "acceptance": acceptance or f"در خزش بعد، این مسئله روی {url} برطرف شده باشد",
        "status": "open",
    }


def to_markdown(tickets: list[dict]) -> str:
    lines = ["# SEO Dev Tickets", ""]
    for i, t in enumerate(tickets, 1):
        lines += [
            f"## {i}. {t.get('type')} — {t.get('priority')}",
            f"- URL: `{t.get('url')}`",
            f"- پذیرش: {t.get('acceptance')}",
            f"- وضعیت: {t.get('status')}",
            "",
        ]
    return "\n".join(lines)


def to_json(tickets: list[dict]) -> str:
    return json.dumps(tickets, ensure_ascii=False, indent=2)

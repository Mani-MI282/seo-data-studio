"""15-minute report readiness + brief text."""

from __future__ import annotations

from typing import Any


def readiness(has_crawl: bool, open_tasks: int, has_war_log: bool) -> dict[str, Any]:
    score = 0
    gaps = []
    if has_crawl:
        score += 40
    else:
        gaps.append("خزش/snapshot نداریم")
    if open_tasks <= 15:
        score += 30
    else:
        gaps.append("تسک باز زیاد است")
    if has_war_log:
        score += 30
    else:
        gaps.append("War Log خالی است")
    return {"score": score, "ready": score >= 70, "gaps": gaps}


def brief_markdown(project_name: str, health_score, must: list[str], war_lines: list[str]) -> str:
    lines = [
        f"# گزارش ۱۵ دقیقه‌ای — {project_name}",
        "",
        f"**امتیاز سلامت:** {health_score if health_score is not None else '—'}",
        "",
        "## سه اقدام",
    ]
    for m in (must or [])[:3]:
        lines.append(f"- {m}")
    if war_lines:
        lines += ["", "## اخیراً"]
        for w in war_lines[:5]:
            lines.append(f"- {w}")
    return "\n".join(lines)

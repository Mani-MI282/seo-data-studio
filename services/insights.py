"""Derived, real-data insights used by the dashboard, header and history page."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

import pandas as pd

import analyze as analyzer
import db

KIND_LABELS = {
    "gsc": "Google Search Console",
    "ga4": "Google Analytics 4",
    "crawl": "خزش سایت",
    "broken": "لینک شکسته",
    "backlinks": "بک‌لینک",
    "links": "لینک داخلی",
    "other": "سایر",
}

RECORD_LABELS = {
    "task": "وظیفه",
    "note": "یادداشت",
    "rule": "قانون",
    "brief": "بریف محتوا",
    "experiment": "آزمایش",
    "knowledge": "بانک دانش",
}

RANGE_OPTIONS = {
    "all": "همه زمان‌ها",
    "7d": "۷ روز اخیر",
    "30d": "۳۰ روز اخیر",
    "90d": "۹۰ روز اخیر",
    "year": "سال جاری",
}

DONE_STATUSES = {"انجام‌شده", "نادیده گرفته‌شده"}

PRIORITY_TONES = {
    "بالا": ("danger", "بحرانی"),
    "بحرانی": ("danger", "بحرانی"),
    "high": ("danger", "بحرانی"),
    "critical": ("danger", "بحرانی"),
    "متوسط": ("warning", "هشدار"),
    "warning": ("warning", "هشدار"),
    "medium": ("warning", "هشدار"),
    "پایین": ("info", "معمولی"),
    "low": ("info", "معمولی"),
    "info": ("info", "معمولی"),
}


def parse_iso(value) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except ValueError:
        return None


def range_start(range_key: str, now: datetime | None = None) -> datetime | None:
    if not range_key or range_key == "all":
        return None
    now = now or datetime.now()
    if range_key == "7d":
        return now - timedelta(days=7)
    if range_key == "30d":
        return now - timedelta(days=30)
    if range_key == "90d":
        return now - timedelta(days=90)
    if range_key == "year":
        return datetime(now.year, 1, 1)
    return None


def in_range(created, range_key: str, now: datetime | None = None) -> bool:
    start = range_start(range_key, now)
    if start is None:
        return True
    dt = parse_iso(created)
    if dt is None:
        return False
    return dt >= start


def filter_snapshots(project_id: int, range_key: str = "all", now: datetime | None = None) -> list[dict]:
    rows = db.snapshots(project_id)
    return [row for row in rows if in_range(row.get("created"), range_key, now)]


def snapshot_issue_summary(snapshot: dict) -> dict:
    """Run the existing analyzer and return real issue counts for a snapshot."""
    df = db.load_snapshot(snapshot["id"])
    tables = analyzer.analyze(df, snapshot.get("kind") or "other")
    issues = tables.get("موارد بررسی")
    if issues is None or not isinstance(issues, pd.DataFrame) or issues.empty:
        issues = pd.DataFrame(columns=["url", "type", "evidence", "priority"])
    high = 0
    if "priority" in issues.columns:
        high = int(issues["priority"].astype(str).isin(["بالا", "بحرانی", "high", "critical"]).sum())
    groups = []
    if "type" in issues.columns and not issues.empty:
        for issue_type, group in issues.groupby("type", dropna=False):
            priorities = set(group.get("priority", pd.Series(dtype=str)).astype(str))
            highest = "پایین"
            for candidate in ("بالا", "بحرانی", "high", "critical"):
                if candidate in priorities:
                    highest = "بالا"
                    break
            else:
                for candidate in ("متوسط", "warning", "medium"):
                    if candidate in priorities:
                        highest = "متوسط"
                        break
            groups.append({"type": str(issue_type), "count": int(len(group)), "priority": highest})
        groups.sort(key=lambda item: (-item["count"], item["type"]))
    return {"total": int(len(issues)), "high": high, "by_type": groups, "issues": issues}


def priority_groups(issues_df: pd.DataFrame, limit: int = 6) -> list[dict]:
    if issues_df is None or not isinstance(issues_df, pd.DataFrame) or issues_df.empty:
        return []
    if "type" not in issues_df.columns:
        return []
    result = []
    for issue_type, group in issues_df.groupby("type", dropna=False):
        priorities = [str(p) for p in group.get("priority", pd.Series(dtype=str)).tolist()]
        rank = 0
        chosen = "پایین"
        for value in priorities:
            tone_rank = {"danger": 3, "warning": 2, "info": 1}.get(PRIORITY_TONES.get(value, ("info", ""))[0], 1)
            if tone_rank > rank:
                rank = tone_rank
                chosen = value
        tone, tone_label = PRIORITY_TONES.get(chosen, ("info", "معمولی"))
        result.append(
            {
                "type": str(issue_type),
                "count": int(len(group)),
                "priority": chosen,
                "tone": tone,
                "tone_label": tone_label,
            }
        )
    result.sort(key=lambda item: (-item["count"], item["type"]))
    return result[:limit]


def dashboard_metrics(project_id: int, range_key: str = "all", now: datetime | None = None) -> dict:
    snaps = filter_snapshots(project_id, range_key, now)
    latest = snaps[0] if snaps else None
    issues = {"total": 0, "high": 0, "by_type": [], "issues": pd.DataFrame()}
    if latest:
        try:
            issues = snapshot_issue_summary(latest)
        except Exception:
            issues = {"total": 0, "high": 0, "by_type": [], "issues": pd.DataFrame()}

    tasks = db.records(project_id, "task")
    open_tasks = [task for task in tasks if str(task.get("status", "")) not in DONE_STATUSES]

    broken_count = None
    broken_snapshot_id = None
    broken_snapshot = next((row for row in snaps if row.get("kind") == "broken"), None)
    if broken_snapshot:
        broken_snapshot_id = broken_snapshot["id"]
        try:
            broken_count = snapshot_issue_summary(broken_snapshot)["total"]
        except Exception:
            broken_count = None
    elif issues["by_type"]:
        matched = [item["count"] for item in issues["by_type"] if "لینک" in item["type"] and ("شکسته" in item["type"] or "خراب" in item["type"])]
        if matched:
            broken_count = sum(matched)
            broken_snapshot_id = latest["id"] if latest else None

    kind_counts = Counter(row.get("kind") or "other" for row in snaps)
    return {
        "snapshots": snaps,
        "snapshot_count": len(snaps),
        "latest": latest,
        "issues_total": issues["total"],
        "issues_high": issues["high"],
        "issues_df": issues["issues"],
        "by_type": issues["by_type"],
        "open_tasks": len(open_tasks),
        "tasks_total": len(tasks),
        "broken_count": broken_count,
        "kind_counts": dict(kind_counts),
        "range_key": range_key,
    }


def trend_series(project_id: int, range_key: str = "all", max_points: int = 6, now: datetime | None = None) -> list[dict]:
    snaps = list(reversed(filter_snapshots(project_id, range_key, now)))
    snaps = snaps[-max_points:]
    series = []
    for snapshot in snaps:
        try:
            summary = snapshot_issue_summary(snapshot)
        except Exception:
            continue
        created = str(snapshot.get("created") or "")
        series.append(
            {
                "id": snapshot["id"],
                "name": snapshot.get("name") or f"Snapshot #{snapshot['id']}",
                "kind": snapshot.get("kind") or "other",
                "created": created,
                "label": created[5:10] if len(created) >= 10 else created,
                "total": summary["total"],
                "high": summary["high"],
            }
        )
    return series


def record_page(kind: str, payload: dict) -> tuple[str, dict]:
    if kind == "task":
        return "tasks", {}
    if kind == "rule":
        return "rules", {}
    if kind == "brief":
        return "brief", {}
    if kind == "experiment":
        return "experiments", {}
    if kind == "knowledge":
        return "knowledge", {}
    if kind == "note" and payload.get("url"):
        return "url_profile", {"url": payload.get("url")}
    return "history", {}


def record_title(kind: str, payload: dict) -> str:
    if kind == "note":
        url = payload.get("url")
        return f"یادداشت برای {url}" if url else "یادداشت"
    title = payload.get("title") or payload.get("name") or "بدون عنوان"
    if kind == "rule":
        return f"قانون: {title}"
    return str(title)


def record_meta(kind: str, payload: dict) -> str:
    label = RECORD_LABELS.get(kind, kind)
    parts = [label]
    if payload.get("status"):
        parts.append(str(payload["status"]))
    if payload.get("owner"):
        parts.append(f"مسئول: {payload['owner']}")
    if payload.get("priority"):
        parts.append(f"اولویت: {payload['priority']}")
    return " • ".join(parts)


def recent_activity(project_id: int, range_key: str = "all", limit: int = 8, now: datetime | None = None) -> list[dict]:
    items: list[dict] = []
    for snapshot in filter_snapshots(project_id, range_key, now):
        items.append(
            {
                "kind": "snapshot",
                "icon": "database",
                "title": f"ثبت داده: {snapshot.get('name') or snapshot.get('filename') or 'Snapshot'}",
                "meta": f"{KIND_LABELS.get(snapshot.get('kind'), snapshot.get('kind') or 'داده')} • {snapshot.get('row_count', 0)} ردیف",
                "time": snapshot.get("created") or "",
                "page": "analysis",
                "params": {"snapshot": snapshot["id"]},
            }
        )
    for record in db.all_records(project_id):
        if not in_range(record.get("created"), range_key, now):
            continue
        page, params = record_page(record.get("kind", ""), record)
        items.append(
            {
                "kind": record.get("kind"),
                "icon": {
                    "task": "list-checks",
                    "note": "file-text",
                    "rule": "scale",
                    "brief": "notebook-pen",
                    "experiment": "flask-conical",
                    "knowledge": "library",
                }.get(record.get("kind"), "activity"),
                "title": record_title(record.get("kind", ""), record),
                "meta": record_meta(record.get("kind", ""), record),
                "time": record.get("created") or "",
                "page": page,
                "params": params,
            }
        )
    items.sort(key=lambda item: item.get("time") or "", reverse=True)
    return items[:limit]


def notifications(project_id: int, range_key: str = "all", limit: int = 8, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now()
    items: list[dict] = []
    for snapshot in filter_snapshots(project_id, range_key, now)[:3]:
        items.append(
            {
                "tone": "info",
                "icon": "database",
                "title": f"داده جدید ثبت شد: {snapshot.get('name') or snapshot.get('filename') or 'Snapshot'}",
                "meta": f"{KIND_LABELS.get(snapshot.get('kind'), snapshot.get('kind') or 'داده')} • {snapshot.get('row_count', 0)} ردیف",
                "time": snapshot.get("created") or "",
                "page": "analysis",
                "params": {"snapshot": snapshot["id"]},
            }
        )
    for task in db.records(project_id, "task"):
        if str(task.get("status", "")) in DONE_STATUSES:
            continue
        due = parse_iso(task.get("due"))
        if due and due.date() < now.date():
            items.append(
                {
                    "tone": "warning",
                    "icon": "clock",
                    "title": f"وظیفه عقب‌افتاده: {task.get('title') or 'بدون عنوان'}",
                    "meta": f"موعد: {task.get('due')} • وضعیت: {task.get('status', '—')}",
                    "time": task.get("due") or task.get("created") or "",
                    "page": "tasks",
                    "params": {"status": "open"},
                }
            )
    items.sort(key=lambda item: item.get("time") or "", reverse=True)
    return items[:limit]


def project_label(project: dict) -> str:
    return str(project.get("name") or "پروژه")


def format_bytes(size: int | float) -> str:
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"

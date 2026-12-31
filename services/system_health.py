"""Local system health checks — free, no external SaaS."""

from __future__ import annotations

import os
from pathlib import Path


def check(data_dir: Path) -> list[dict]:
    rows = []
    db = data_dir / "studio.sqlite3"
    rows.append({"item": "دیتابیس", "ok": db.exists(), "detail": str(db) if db.exists() else "نیست"})
    rows.append({"item": "پوشه data", "ok": data_dir.is_dir(), "detail": str(data_dir)})
    jobs = data_dir / "jobs"
    n = len(list(jobs.glob("*.json"))) if jobs.exists() else 0
    rows.append({"item": "jobهای ذخیره‌شده", "ok": True, "detail": str(n)})
    smtp = bool(os.environ.get("SMTP_HOST") or (data_dir / "notify_settings.json").exists())
    rows.append({"item": "تنظیم اعلان", "ok": smtp, "detail": "فایل/env" if smtp else "تنظیم نشده"})
    try:
        import redis  # noqa

        rows.append({"item": "بسته redis", "ok": True, "detail": "نصب است (اختیاری)"})
    except Exception:
        rows.append({"item": "بسته redis", "ok": True, "detail": "نصب نیست — thread worker"})
    return rows

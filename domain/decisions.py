"""Weekly decision engine from crawl + tasks."""

from __future__ import annotations

from typing import Any

import pandas as pd


def build_weekly_plan(pages_df: pd.DataFrame | None, open_tasks: int = 0) -> dict[str, Any]:
    must, maybe, skip = [], [], []
    if pages_df is None or pages_df.empty:
        must.append("اولین خزش یا import خروجی Frog را انجام دهید")
        maybe.append("اتصال فایل GSC در ورود داده")
        skip.append("بهینه‌سازی جزئی قبل از داشتن داده پایه")
        return {"must": must[:3], "maybe": maybe[:2], "skip": skip[:1]}

    if "status" in pages_df.columns:
        bad = pages_df[pd.to_numeric(pages_df["status"], errors="coerce") >= 400]
        if len(bad):
            must.append(f"رفع {len(bad)} URL با وضعیت ۴xx/۵xx")
    if "title" in pages_df.columns:
        mt = pages_df[pages_df["title"].astype(str).str.strip().isin(["", "nan", "None"])]
        if len(mt):
            must.append(f"نوشتن title برای {len(mt)} صفحه")
    if "h1" in pages_df.columns:
        mh = pages_df[pages_df["h1"].astype(str).str.strip().isin(["", "nan", "None"])]
        if len(mh) and len(must) < 3:
            must.append(f"تکمیل H1 برای {len(mh)} صفحه")
    if open_tasks:
        maybe.append(f"بستن {open_tasks} تسک باز در صف")
    maybe.append("مرور مقایسه با خزش/snapshot قبلی")
    if not must:
        must.append("گزارش مدیریتی و ارسال ایمیل وضعیت")
        must.append("بررسی صفحات با thin content")
    skip.append("بازنویسی گسترده صفحات سالم با ترافیک پایدار")
    while len(must) < 3:
        must.append("ثبت War Log و تصمیم‌های هفته")
        break
    return {"must": must[:3], "maybe": maybe[:2], "skip": skip[:1]}

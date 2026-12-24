"""Backup page: live download, manual backup creation and backup listing."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

import db
from services import insights
from ui.components import callout, empty_state, help_box, page_header, render_table
from ui.icons import icon


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "بکاپ و بازیابی",
        "از دیتابیس محلی SQLite پشتیبان بگیرید و نسخه‌های پشتیبان را مشاهده و دانلود کنید.",
    )
    callout(
        "پشتیبان کامل شامل داده‌های همه پروژه‌ها و تنظیمات است و ممکن است حاوی داده حساس باشد. فایل پشتیبان را در جای امن نگه دارید و آن را در GitHub قرار ندهید.",
        "warning",
        "shield-check",
    )

    action_col, download_col = st.columns(2)
    with action_col:
        if st.button("ایجاد نسخه پشتیبان جدید", type="primary", key="backup_create"):
            path = db.create_backup("manual")
            st.success(f"نسخه پشتیبان ساخته شد: {path.name}")
    backups = db.list_backups()
    with download_col:
        st.download_button(
            "دانلود پشتیبان فعلی SQLite",
            db.read_db_bytes(),
            "studio.sqlite3",
            mime="application/x-sqlite3",
            key="backup_download_live",
        )

    st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
    if backups:
        latest = backups[0]
        latest_bytes = Path(latest["path"]).read_bytes()
        st.download_button(
            f"دانلود آخرین بکاپ ({latest['name']})",
            latest_bytes,
            latest["name"],
            mime="application/x-sqlite3",
            key="backup_download_latest",
        )
        table = pd.DataFrame(
            [
                {
                    "نام فایل": item["name"],
                    "تاریخ ساخت": item["created"][:19].replace("T", " "),
                    "حجم": insights.format_bytes(item["size"]),
                    "دلیل": item["reason"],
                }
                for item in backups
            ]
        )
        render_table(table, key="backup_list", page_id=None, page_size=10, searchable=False)
    else:
        empty_state(
            "هنوز نسخه پشتیبانی ساخته نشده است",
            "با دکمه «ایجاد نسخه پشتیبان جدید» یک نسخه در پوشه data/backups ذخیره کنید. پیش از مهاجرت دیتابیس هم به‌صورت خودکار بکاپ گرفته می‌شود.",
            "database",
        )

    callout(
        "بازیابی از رابط کاربری در فاز ۱۰ با اعتبارسنجی فایل، تأیید کاربر و بکاپ خودکار قبل از بازیابی اضافه می‌شود. "
        "تا آن زمان برای بازیابی دستی، کانتینر را متوقف کنید، فایل بکاپ را با data/studio.sqlite3 جایگزین کنید و دوباره اجرا کنید.",
        "info",
        "rotate-ccw",
    )
    help_box(
        [
            ("این ابزار چه می‌کند؟", "از دیتابیس SQLite نسخه پشتیبان می‌سازد، نسخه‌ها را فهرست می‌کند و امکان دانلود نسخه فعلی یا آخرین بکاپ را می‌دهد."),
            ("چه داده‌ای نیاز دارد؟", "دیتابیس محلی برنامه؛ نیازی به انتخاب پروژه نیست چون بکاپ کامل است."),
            ("نتیجه چه معنایی دارد؟", "فایل‌های studio-*.sqlite3 در data/backups ذخیره می‌شوند و در Volume داکر باقی می‌مانند."),
            ("محدودیت‌ها", "بازیابی از UI، اعتبارسنجی فایل بکاپ و بکاپ زمان‌بندی‌شده در فاز ۱۰ اضافه می‌شوند. بکاپ خودکار پیش از مهاجرت در همین نسخه فعال است."),
        ]
    )

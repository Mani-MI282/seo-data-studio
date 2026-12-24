"""History page: real snapshots and team activity (no fake processing queue)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import db
from services import insights
from ui.components import (
    badge,
    callout,
    empty_state,
    esc,
    help_box,
    page_header,
    render_table,
)
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import no_project_state


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "تاریخچه پردازش",
        "تاریخچه واقعی داده‌های ثبت‌شده و فعالیت‌های پروژه. صف پردازش پس‌زمینه در فاز ۱۰ فعال می‌شود.",
    )
    if no_project_state(project_id, "تاریخچه پردازش", ""):
        return

    callout(
        "در این نسخه پردازش‌ها به‌صورت همگام هنگام ورود داده اجرا می‌شوند و صف پس‌زمینه وجود ندارد. "
        "برای جلوگیری از نمایش وضعیت ساختگی، این صفحه فقط Snapshotها و رکوردهای واقعی دیتابیس را نشان می‌دهد.",
        "info",
        "history",
    )
    snaps = insights.filter_snapshots(project_id, range_key)
    records = [record for record in db.all_records(project_id) if insights.in_range(record.get("created"), range_key)]

    if not snaps and not records:
        empty_state(
            "در این بازه فعالیتی ثبت نشده است",
            "داده یا رکورد جدیدی در بازه انتخاب‌شده وجود ندارد.",
            "history",
        )
        return

    if snaps:
        st.markdown(
            f'<div class="sds-card-title" style="margin-bottom:8px">{icon("database", 17)} داده‌های ثبت‌شده '
            f'<span class="sds-badge sds-badge-neutral" style="margin-inline-start:6px">{len(snaps)}</span></div>',
            unsafe_allow_html=True,
        )
        rows = []
        for snapshot in snaps:
            href = build_url(page="analysis", project_id=project_id, snapshot=snapshot["id"])
            kind_label = insights.KIND_LABELS.get(snapshot.get("kind"), snapshot.get("kind") or "داده")
            rows.append(
                f'<tr><td><span class="sds-ltr">#{snapshot["id"]}</span></td>'
                f'<td>{esc(snapshot.get("name") or snapshot.get("filename") or "Snapshot")}</td>'
                f'<td>{badge(kind_label, "info")}</td>'
                f'<td><span class="sds-ltr">{snapshot.get("row_count", 0)}</span></td>'
                f'<td><span class="sds-ltr">{esc(snapshot.get("filename") or "—")}</span></td>'
                f'<td><span class="sds-ltr">{esc(str(snapshot.get("created") or "")[:19].replace("T", " "))}</span></td>'
                f'<td><a class="sds-url-link" href="{esc(href)}" target="_self">مشاهده تحلیل</a></td></tr>'
            )
        st.markdown(
            '<div class="sds-table-wrap" style="max-height:none"><table class="sds-table">'
            "<thead><tr><th>شناسه</th><th>نام داده</th><th>نوع</th><th>ردیف</th><th>نام فایل</th><th>زمان ثبت</th><th></th></tr></thead>"
            f'<tbody>{"".join(rows)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    if records:
        st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sds-card-title" style="margin-bottom:8px">{icon("activity", 17)} فعالیت‌های تیم '
            f'<span class="sds-badge sds-badge-neutral" style="margin-inline-start:6px">{len(records)}</span></div>',
            unsafe_allow_html=True,
        )
        activity = pd.DataFrame(
            [
                {
                    "نوع": insights.RECORD_LABELS.get(record.get("kind"), record.get("kind") or ""),
                    "عنوان": insights.record_title(record.get("kind", ""), record),
                    "شرح": insights.record_meta(record.get("kind", ""), record),
                    "زمان ثبت": str(record.get("created") or "")[:19].replace("T", " "),
                }
                for record in records
            ]
        )
        render_table(activity, key="history_records", project_id=project_id, page_size=25)

    help_box(
        [
            ("این صفحه چه می‌کند؟", "همه Snapshotها و فعالیت‌های ثبت‌شده پروژه را در بازه انتخاب‌شده نشان می‌دهد."),
            ("چه داده‌ای نیاز دارد؟", "Snapshotهای ذخیره‌شده و رکوردهای وظیفه، قانون، یادداشت، بریف، آزمایش و بانک دانش."),
            ("نتیجه چه معنایی دارد؟", "زمان ثبت و نوع هر رکورد واقعی است؛ برای دیدن تحلیل هر Snapshot روی «مشاهده تحلیل» کلیک کنید."),
            ("محدودیت‌ها", "صف پردازش پس‌زمینه، وضعیت در حال اجرا/منتظر/ناموفق، زمان شروع و پایان و اجرای مجدد در فاز ۱۰ با Worker اضافه می‌شوند."),
        ]
    )

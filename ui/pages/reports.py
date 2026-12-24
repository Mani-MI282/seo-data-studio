"""Report export page for a selected snapshot."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import analyze as analyzer
import db
from services import insights
from ui.components import (
    badge,
    callout,
    download_buttons,
    empty_state,
    help_box,
    page_header,
    render_table,
)
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import no_project_state


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "گزارش‌ساز",
        "خروجی Excel، Word و CSV از تحلیل یک Snapshot بگیرید. گزارش‌های مدیریتی کامل و گزارش‌های اختصاصی در فاز ۱۰ اضافه می‌شوند.",
    )
    if no_project_state(project_id, "گزارش‌ساز", ""):
        return

    snaps = insights.filter_snapshots(project_id, range_key)
    if not snaps:
        empty_state(
            "برای ساخت گزارش داده لازم است",
            "ابتدا یک Snapshot وارد کنید یا بازه زمانی را تغییر دهید.",
            "file-bar-chart",
            f'<a class="sds-btn sds-btn-primary" href="{build_url(page="ingest", project_id=project_id)}" target="_self">{icon("upload-cloud", 15)} ورود داده</a>',
        )
        return

    ids = [row["id"] for row in snaps]
    labels = {
        row["id"]: f"{row.get('name') or row.get('filename') or 'Snapshot'} | "
        f"{insights.KIND_LABELS.get(row.get('kind'), row.get('kind') or 'داده')} | "
        f"{str(row.get('created') or '')[:16].replace('T', ' ')} | #{row['id']}"
        for row in snaps
    }
    if st.session_state.get("sds_reports_snapshot") not in ids:
        st.session_state["sds_reports_snapshot"] = ids[0]
    snapshot_id = st.selectbox(
        "داده برای گزارش",
        options=ids,
        key="sds_reports_snapshot",
        format_func=lambda sid: labels[sid],
    )
    snapshot = next(row for row in snaps if row["id"] == snapshot_id)
    kind = snapshot.get("kind") or "other"
    row_count_text = f"{snapshot.get('row_count', 0)} ردیف"
    file_text = snapshot.get("filename") or "بدون نام فایل"
    st.markdown(
        f'<div class="sds-page-meta">{badge(insights.KIND_LABELS.get(kind, kind), "info", "database")}'
        f'{badge(row_count_text, "neutral")}'
        f'{badge(file_text, "neutral", "file")}</div>',
        unsafe_allow_html=True,
    )
    with st.spinner("در حال آماده‌سازی جداول گزارش..."):
        data = db.load_snapshot(snapshot_id)
        tables = analyzer.analyze(data, kind)
    summary = pd.DataFrame(
        [{"نام جدول": name, "تعداد ردیف": len(table)} for name, table in tables.items()]
    )
    st.markdown('<div class="sds-card-title" style="margin-bottom:8px">بخش‌های گزارش</div>', unsafe_allow_html=True)
    render_table(summary, key=f"reports_summary_{snapshot_id}", project_id=project_id, page_size=20, searchable=False)
    callout(
        "خروجی Excel شامل شیت‌های دسته‌بندی‌شده با فیلتر، Freeze Pane و ستون‌های مناسب است. خروجی Word راست‌چین با فونت Arial ساخته می‌شود. "
        "در جدول لینک‌های خراب، ستون Server response متن ساده باقی می‌ماند و به لینک تبدیل نمی‌شود.",
        "info",
        "file-spreadsheet",
    )
    download_buttons(tables, key_prefix=f"reports_{snapshot_id}")
    help_box(
        [
            ("این ابزار چه می‌کند؟", "خروجی تحلیل‌های Snapshot انتخاب‌شده را در قالب Excel چندشیتی، Word راست‌چین و CSV تولید می‌کند."),
            ("چه داده‌ای نیاز دارد؟", "یک Snapshot ذخیره‌شده در پروژه فعال."),
            ("نتیجه چه معنایی دارد؟", "هر شیت Excel معادل یکی از جدول‌های تحلیل است و خروجی CSV مربوط به اولین جدول گزارش است."),
            ("محدودیت‌ها", "گزارش مدیریتی با جلد، نمودار و خلاصه اجرایی، گزارش‌های تخصصی و انتخاب بخش‌ها در فاز ۱۰ اضافه می‌شوند. در این نسخه محتوای گزارش همان جداول تحلیل واقعی است."),
        ]
    )

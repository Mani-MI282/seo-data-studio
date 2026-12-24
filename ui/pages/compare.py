"""Period comparison page (snapshot key-set comparison, no false 'fixed' claims)."""
from __future__ import annotations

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
        "مقایسه دوره‌ای",
        "دو Snapshot از یک پروژه را بر اساس یک کلید مشترک مقایسه کنید و ببینید کدام کلیدها جدید، مشترک یا در داده جدید مشاهده‌نشده‌اند.",
    )
    if no_project_state(project_id, "مقایسه دوره‌ای", ""):
        return

    snaps = insights.filter_snapshots(project_id, range_key)
    if len(snaps) < 2:
        empty_state(
            "برای مقایسه حداقل دو Snapshot لازم است",
            "در بازه انتخاب‌شده کمتر از دو داده ذخیره شده است. داده جدید وارد کنید یا بازه زمانی را تغییر دهید.",
            "git-compare-arrows",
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
    if st.session_state.get("sds_compare_old") not in ids:
        st.session_state["sds_compare_old"] = ids[1]
    if st.session_state.get("sds_compare_new") not in ids:
        st.session_state["sds_compare_new"] = ids[0]

    col_old, col_new = st.columns(2)
    with col_old:
        old_id = st.selectbox("داده قدیمی‌تر", options=ids, key="sds_compare_old", format_func=lambda sid: labels[sid])
    with col_new:
        new_id = st.selectbox("داده جدیدتر", options=ids, key="sds_compare_new", format_func=lambda sid: labels[sid])

    old_snap = next(row for row in snaps if row["id"] == old_id)
    new_snap = next(row for row in snaps if row["id"] == new_id)
    old_kind = old_snap.get("kind") or "other"
    new_kind = new_snap.get("kind") or "other"
    st.markdown(
        f'<div class="sds-page-meta">{badge(f"قدیمی: {insights.KIND_LABELS.get(old_kind, old_kind)}", "neutral", "database")}'
        f'{badge(f"جدید: {insights.KIND_LABELS.get(new_kind, new_kind)}", "neutral", "database")}</div>',
        unsafe_allow_html=True,
    )
    callout(
        "برای مقایسه معتبر، نوع و محدوده دو خروجی باید یکسان باشد. نبودن یک URL در فایل جدید به معنی رفع مشکل نیست؛ "
        "ممکن است آن URL در خزش یا فایل جدید بررسی نشده باشد. این نسخه فقط مجموعه کلیدها را مقایسه می‌کند.",
        "warning",
        "alert-triangle",
    )
    if old_kind != new_kind:
        callout("نوع داده دو Snapshot متفاوت است؛ نتیجه این مقایسه ممکن است گمراه‌کننده باشد.", "danger", "alert-triangle")

    if old_id == new_id:
        empty_state("دو داده متفاوت انتخاب کنید", "برای مقایسه، داده قدیمی و جدید باید متفاوت باشند.", "git-compare-arrows")
        return

    with st.spinner("در حال بارگذاری دو Snapshot..."):
        old_data = db.load_snapshot(old_id)
        new_data = db.load_snapshot(new_id)
    common_keys = sorted(set(old_data.columns) & set(new_data.columns))
    if not common_keys:
        st.warning("بین این دو Snapshot ستون مشترکی وجود ندارد که به‌عنوان کلید مقایسه استفاده شود.")
        return
    key = st.selectbox("کلید تطبیق", options=common_keys, key="sds_compare_key")
    with st.spinner("در حال مقایسه..."):
        comparison = analyzer.compare(old_data, new_data, key)

    counts = comparison["state"].value_counts().to_dict() if "state" in comparison.columns else {}
    new_count = counts.get("جدید", 0)
    common_count = counts.get("مشترک", 0)
    missing_count = counts.get("در فایل جدید مشاهده نشد", 0)
    st.markdown(
        f'<div class="sds-page-meta">'
        f'{badge(f"{new_count} مورد جدید", "info")}'
        f'{badge(f"{common_count} مورد مشترک", "neutral")}'
        f'{badge(f"{missing_count} مشاهده‌نشده در داده جدید", "warning")}'
        "</div>",
        unsafe_allow_html=True,
    )
    render_table(comparison, key=f"compare_{old_id}_{new_id}", project_id=project_id, page_size=50)
    download_buttons({"مقایسه": comparison}, key_prefix=f"compare_{old_id}_{new_id}")

    help_box(
        [
            ("این ابزار چه می‌کند؟", "مجموعه کلیدهای دو Snapshot را مقایسه می‌کند و وضعیت هر کلید را جدید، مشترک یا مشاهده‌نشده نشان می‌دهد."),
            ("چه داده‌ای نیاز دارد؟", "دو Snapshot هم‌نوع با یک ستون مشترک مانند url یا query."),
            ("نتیجه چه معنایی دارد؟", "«مشاهده‌نشدن در داده جدید» به معنی رفع مشکل نیست؛ فقط یعنی آن کلید در داده جدید وجود ندارد."),
            ("محدودیت‌ها", "مقایسه سلول‌به‌سلول، تشخیص رفع/برگشت مشکل و مقایسه امتیاز سلامت در فازهای ۹ و ۱۰ اضافه می‌شوند."),
        ]
    )

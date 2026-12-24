"""URL dossier: matching snapshot rows, related records and notes."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import db
from services import insights
from ui.components import (
    badge,
    callout,
    empty_state,
    help_box,
    page_header,
    render_table,
    section_head,
)
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import no_project_state


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "پرونده URLها",
        "همه شواهد مرتبط با یک URL را یکجا ببینید: ردیف‌های Snapshotها، وظایف، یادداشت‌ها و امکان ثبت یادداشت جدید.",
    )
    if no_project_state(project_id, "پرونده URLها", ""):
        return

    qp_url = st.query_params.get("url")
    if qp_url and st.session_state.get("sds_url_qp_applied") != qp_url:
        st.session_state["sds_url_input"] = qp_url
        st.session_state["sds_url_qp_applied"] = qp_url
    st.session_state.setdefault("sds_url_input", "")

    url = st.text_input(
        "URL دقیق صفحه",
        key="sds_url_input",
        placeholder="https://example.com/product/marble/",
    ).strip()
    if not url:
        empty_state(
            "یک URL وارد کنید",
            "URL دقیق را وارد کنید تا ردیف‌های منطبق در همه Snapshotهای این پروژه و رکوردهای مرتبط نمایش داده شوند. "
            "می‌توانید از جست‌وجوی سراسری یا ستون‌های URL در جدول‌های تحلیل هم به این صفحه برسید.",
            "file-text",
        )
        help_box(
            [
                ("این ابزار چه می‌کند؟", "برای یک URL مشخص، ردیف‌های مرتبط در Snapshotها را پیدا می‌کند و وظایف و یادداشت‌های همان URL را نشان می‌دهد."),
                ("چه داده‌ای نیاز دارد؟", "URL دقیق و حداقل یک Snapshot که ستون‌های url، source، target یا broken داشته باشد."),
                ("محدودیت‌ها", "تطبیق فعلی دقیق است و پارامترهای URL را نرمال‌سازی نمی‌کند. تب‌های کامل پرونده URL و اتصال داده‌های مختلف در فاز ۶ اضافه می‌شوند."),
            ]
        )
        return

    snaps = insights.filter_snapshots(project_id, range_key)
    found_any = False
    for snapshot in snaps:
        try:
            data = db.load_snapshot(snapshot["id"])
        except Exception:
            continue
        columns = [column for column in ("url", "source", "target", "broken") if column in data.columns]
        if not columns:
            continue
        mask = pd.Series(False, index=data.index)
        for column in columns:
            mask |= data[column].astype(str).str.strip().eq(url)
        if not mask.any():
            continue
        found_any = True
        rows = data[mask]
        analysis_href = build_url(page="analysis", project_id=project_id, snapshot=snapshot["id"])
        with st.expander(
            f"{snapshot.get('name') or snapshot.get('filename') or 'Snapshot'} — {len(rows)} ردیف منطبق",
            expanded=True,
        ):
            st.markdown(
                f'<div class="sds-page-meta" style="margin-bottom:8px">'
                f'{badge(insights.KIND_LABELS.get(snapshot.get("kind"), snapshot.get("kind") or "داده"), "info", "database")}'
                f'<a class="sds-btn" href="{analysis_href}" target="_self">{icon("chart-no-axes-combined", 14)} مشاهده تحلیل کامل</a>'
                "</div>",
                unsafe_allow_html=True,
            )
            render_table(rows, key=f"url_profile_{snapshot['id']}", project_id=project_id, page_size=25)

    records = [record for record in db.all_records(project_id) if str(record.get("url", "")).strip() == url]
    if records:
        found_any = True
        st.markdown(
            f'<div class="sds-card">{section_head("وظایف و یادداشت‌های مرتبط", "رکوردهای ثبت‌شده با همین URL.", "list-checks")}</div>',
            unsafe_allow_html=True,
        )
        for record in records:
            kind = record.get("kind", "")
            label = insights.RECORD_LABELS.get(kind, kind)
            tone = "info" if kind == "task" else "neutral"
            st.markdown(
                f'<div class="sds-card" style="padding:14px 16px">'
                f'<div class="sds-page-meta" style="margin-top:0">{badge(label, tone)}'
                f'{badge(record.get("status", "—"), "neutral")}'
                f'<span class="sds-muted sds-ltr">{str(record.get("created") or "")[:16].replace("T", " ")}</span></div>'
                f'<div class="sds-activity-title" style="margin-top:8px">{record.get("title") or "یادداشت"}</div>'
                f'<div class="sds-activity-meta">{record.get("text") or ""}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )

    if not found_any:
        callout(
            "برای این URL در Snapshotهای بازه انتخاب‌شده و رکوردهای پروژه ردیفی پیدا نشد. "
            "بازه زمانی را تغییر دهید یا از بخش ورود داده، داده مربوط به این URL را اضافه کنید.",
            "warning",
            "info",
        )

    st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
    with st.form("url_note_form", clear_on_submit=True):
        st.markdown(f'<div class="sds-card-title">{icon("pencil", 17)} ثبت یادداشت برای این URL</div>', unsafe_allow_html=True)
        note = st.text_area("یادداشت صفحه", placeholder="یادداشت، تصمیم یا اقدام انجام‌شده برای این صفحه...")
        submitted = st.form_submit_button("ذخیره یادداشت", type="primary")
        if submitted:
            if not note.strip():
                st.error("متن یادداشت الزامی است.")
            else:
                db.add_record(project_id, "note", {"url": url, "text": note.strip(), "title": "یادداشت صفحه"})
                st.success("یادداشت ذخیره شد.")
                st.rerun()

    help_box(
        [
            ("این ابزار چه می‌کند؟", "ردیف‌های یک URL را در Snapshotها پیدا می‌کند و وظایف و یادداشت‌های همان URL را یکجا نشان می‌دهد."),
            ("چه داده‌ای نیاز دارد؟", "URL دقیق؛ داده‌های Snapshot با ستون url/source/target/broken و رکوردهای دارای فیلد URL."),
            ("نتیجه چه معنایی دارد؟", "هر بخش، شواهد موجود از یک منبع را نشان می‌دهد و لینک «مشاهده تحلیل کامل» به همان Snapshot می‌رود."),
            ("محدودیت‌ها", "تطبیق فعلی دقیق است و پارامترها را حذف نمی‌کند. تب‌های کامل پرونده URL، تاریخچه تغییرات و اتصال بک‌لینک/کلمه کلیدی در فاز ۶ اضافه می‌شوند."),
            ("خطاهای رایج", "اگر ردیفی پیدا نشد، URL را با پروتکل و اسلش انتهایی مطابق داده وارد کنید یا بازه زمانی را تغییر دهید."),
        ]
    )

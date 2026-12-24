"""Analysis page with snapshot selection, issue filters and exports."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import analyze as analyzer
import db
import ingest as ingest_lib
from services import insights
from ui import charts
from ui.components import (
    badge,
    callout,
    download_buttons,
    empty_state,
    esc,
    help_box,
    page_header,
    render_table,
    section_head,
)
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import no_project_state


def _on_snapshot_change() -> None:
    value = st.session_state.get("sds_analysis_snapshot_select")
    if value is not None:
        st.session_state["sds_analysis_snapshot"] = value
        st.query_params["snapshot"] = str(value)
    for key in ("filter", "issue", "priority"):
        if key in st.query_params:
            del st.query_params[key]


def _filter_issues(issues: pd.DataFrame, issue_filter: str | None, priority_filter: str | None) -> pd.DataFrame:
    filtered = issues.copy()
    if issue_filter and "type" in filtered.columns:
        filtered = filtered[filtered["type"].astype(str).eq(issue_filter)]
    if priority_filter and "priority" in filtered.columns:
        if priority_filter == "high":
            values = {"بالا", "بحرانی", "high", "critical"}
        elif priority_filter == "medium":
            values = {"متوسط", "medium", "warning"}
        else:
            values = {"پایین", "low", "info"}
        filtered = filtered[filtered["priority"].astype(str).isin(values)]
    return filtered


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "تحلیل داده",
        "خروجی تحلیل‌های پایه بر اساس نوع Snapshot: فنی، محتوا، لینک‌ها، بک‌لینک، Search Console و Analytics.",
    )
    if no_project_state(project_id, "تحلیل داده", ""):
        return

    snaps = insights.filter_snapshots(project_id, range_key)
    if not snaps:
        if db.snapshots(project_id):
            empty_state(
                "در این بازه زمانی داده‌ای وجود ندارد",
                "بازه زمانی دیگری را انتخاب کنید یا داده جدید وارد کنید.",
                "calendar",
                f'<a class="sds-btn sds-btn-primary" href="{build_url(page="analysis", project_id=project_id, range="all")}" target="_self">نمایش همه زمان‌ها</a>',
            )
        else:
            empty_state(
                "ابتدا داده وارد کنید",
                "برای مشاهده تحلیل، یک فایل از مرکز ورود داده ذخیره کنید.",
                "upload-cloud",
                f'<a class="sds-btn sds-btn-primary" href="{build_url(page="ingest", project_id=project_id)}" target="_self">{icon("upload-cloud", 15)} مرکز ورود داده</a>',
            )
        return

    ids = [row["id"] for row in snaps]
    labels = {
        row["id"]: f"{row.get('name') or row.get('filename') or 'Snapshot'} | "
        f"{insights.KIND_LABELS.get(row.get('kind'), row.get('kind') or 'داده')} | "
        f"{str(row.get('created') or '')[:16].replace('T', ' ')} | #{row['id']}"
        for row in snaps
    }
    qp_snapshot = st.query_params.get("snapshot")
    if qp_snapshot == "latest":
        selected = ids[0]
    elif qp_snapshot and str(qp_snapshot).isdigit() and int(qp_snapshot) in ids:
        selected = int(qp_snapshot)
    elif st.session_state.get("sds_analysis_snapshot") in ids:
        selected = st.session_state.get("sds_analysis_snapshot")
    else:
        selected = ids[0]
    st.session_state["sds_analysis_snapshot"] = selected
    st.session_state["sds_analysis_snapshot_select"] = selected

    selector_col, info_col = st.columns([1.35, 2.0], vertical_alignment="bottom")
    with selector_col:
        st.selectbox(
            "داده برای تحلیل",
            options=ids,
            key="sds_analysis_snapshot_select",
            format_func=lambda sid: labels.get(sid, str(sid)),
            on_change=_on_snapshot_change,
        )
    snapshot = next(row for row in snaps if row["id"] == selected)
    kind = snapshot.get("kind") or "other"
    kind_label = insights.KIND_LABELS.get(kind, kind)
    with info_col:
        row_count_text = f"{snapshot.get('row_count', 0)} ردیف"
        created_text = "ثبت: " + str(snapshot.get("created") or "")[:16].replace("T", " ")
        file_text = snapshot.get("filename") or "بدون نام فایل"
        st.markdown(
            f'<div class="sds-page-meta" style="padding-bottom:4px">'
            f'{badge(kind_label, "info", "database")}'
            f'{badge(row_count_text, "neutral")}'
            f'{badge(created_text, "neutral", "clock")}'
            f'{badge(file_text, "neutral", "file")}'
            "</div>",
            unsafe_allow_html=True,
        )

    with st.spinner("در حال اجرای تحلیل..."):
        data = db.load_snapshot(selected)
        tables = analyzer.analyze(data, kind)

    only_issues = st.query_params.get("filter") == "issues"
    issue_filter = st.query_params.get("issue")
    priority_filter = st.query_params.get("priority")

    if only_issues or issue_filter or priority_filter:
        active = []
        if issue_filter:
            active.append(f"نوع مورد: {issue_filter}")
        if priority_filter:
            active.append("اولویت: بالا" if priority_filter == "high" else f"اولویت: {priority_filter}")
        if only_issues and not active:
            active.append("همه موارد قابل بررسی")
        clear_href = build_url(page="analysis", project_id=project_id, snapshot=selected)
        callout(
            "فیلتر فعال — "
            + esc(" • ".join(active))
            + f' — <a href="{esc(clear_href)}" target="_self" style="font-weight:600">حذف فیلتر</a>',
            "info",
            "filter",
        )
        issues = tables.get("موارد بررسی")
        if issues is None or not isinstance(issues, pd.DataFrame) or issues.empty:
            empty_state(
                "مورد قابل بررسی یافت نشد",
                "تحلیل این Snapshot موردی مطابق فیلتر انتخاب‌شده برنگرداند.",
                "check-circle",
                f'<a class="sds-btn" href="{esc(clear_href)}" target="_self">حذف فیلتر</a>',
            )
        else:
            filtered = _filter_issues(issues, issue_filter, priority_filter)
            if filtered.empty:
                empty_state(
                    "موردی با این فیلتر یافت نشد",
                    "فیلتر را حذف کنید تا همه موارد قابل بررسی این Snapshot نمایش داده شوند.",
                    "search",
                    f'<a class="sds-btn sds-btn-primary" href="{esc(clear_href)}" target="_self">حذف فیلتر</a>',
                )
            else:
                st.markdown(
                    section_head(
                        "موارد قابل بررسی",
                        "ردیف‌های فیلترشده از خروجی تحلیل همین Snapshot؛ ستون‌های URL قابل کلیک هستند.",
                        "alert-triangle",
                    ),
                    unsafe_allow_html=True,
                )
                render_table(
                    filtered,
                    key=f"analysis_filtered_{selected}_{issue_filter or 'all'}_{priority_filter or 'all'}",
                    project_id=project_id,
                )
                download_buttons({"موارد قابل بررسی": filtered}, key_prefix=f"analysis_filtered_{selected}")
        help_box(
            [
                ("این فیلتر چه می‌کند؟", "فقط جدول «موارد قابل بررسی» را نشان می‌دهد تا از کارت‌های داشبورد مستقیماً به ردیف‌های همان شاخص برسید."),
                ("نتیجه چه معنایی دارد؟", "هر ردیف یک مورد قابل بررسی است که تحلیل پایه روی داده همین Snapshot پیدا کرده؛ اولویت‌ها از قوانین تحلیل فعلی می‌آیند."),
                ("محدودیت", "این خروجی هنوز امتیاز سلامت یا موتور قوانین کامل نیست؛ آن‌ها در فاز ۸ اضافه می‌شوند."),
            ]
        )
        return

    if kind == "gsc" and "clicks" in data.columns and "url" in data.columns:
        clicks = data.assign(clicks=ingest_lib.num(data["clicks"]))
        grouped = clicks.groupby("url")["clicks"].sum().sort_values(ascending=False).head(10)
        if len(grouped):
            items = [
                {"label": str(url), "value": int(value) if float(value).is_integer() else round(float(value), 1)}
                for url, value in grouped.items()
            ]
            st.markdown(
                f'<div class="sds-card">{section_head("بیشترین کلیک بر اساس URL", "ده URL با بیشترین مجموع کلیک در این Snapshot.", "chart-no-axes-combined")}{charts.hbar_list(items)}</div>',
                unsafe_allow_html=True,
            )

    for index, (name, table) in enumerate(tables.items()):
        with st.expander(f"{name} — {len(table)} ردیف", expanded=True):
            render_table(
                table,
                key=f"analysis_{selected}_{index}",
                project_id=project_id,
            )

    st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="sds-card-title" style="margin-bottom:10px">{icon("download", 17)} خروجی تحلیل‌ها</div>',
        unsafe_allow_html=True,
    )
    download_buttons(tables, key_prefix=f"analysis_{selected}")
    st.caption("خروجی Excel با شیت‌های دسته‌بندی‌شده و Word راست‌چین تولید می‌شود؛ ستون Server response در Excel متن ساده باقی می‌ماند.")

    help_box(
        [
            ("این ابزار چه می‌کند؟", "داده ذخیره‌شده را بر اساس نوع آن تحلیل می‌کند: خطاهای HTTP، تکرار عنوان/متا/H1، فرصت‌های CTR، کوئری چندصفحه‌ای، زنجیره ریدایرکت، توزیع بک‌لینک و لینک داخلی."),
            ("چه داده‌ای نیاز دارد؟", "یک Snapshot ذخیره‌شده. نتایج به ستون‌های موجود در همان فایل وابسته است؛ ستون‌های غایب نادیده گرفته می‌شوند."),
            ("نتیجه چه معنایی دارد؟", "هر جدول یک خروجی تحلیلی است و جدول «موارد قابل بررسی» خلاصه‌ای از URL، نوع مورد، شواهد و اولویت است."),
            ("محدودیت‌ها", "تحلیل‌ها روی داده همان Snapshot انجام می‌شوند و جای خزش زنده یا موتور قوانین کامل را نمی‌گیرند. تشخیص یتیم بودن فقط با منابع مکمل معتبر است."),
            ("خطاهای رایج", "اگر جدولی خالی است، احتمالاً ستون‌های لازم در نگاشت شما وجود ندارد. ستون‌ها را در ورود داده بررسی کنید."),
        ]
    )

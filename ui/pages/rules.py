"""Single-condition custom rules evaluated against a stored snapshot."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import db
import ingest as ingest_lib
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

OPERATORS = ["بزرگتر", "کوچکتر", "برابر", "شامل"]
PRIORITIES = ["بالا", "متوسط", "پایین"]


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "موتور قوانین",
        "قوانین تک‌شرطی اختصاصی تعریف کنید و آن‌ها را روی یک Snapshot اجرا کنید. قانون‌ها برای همین پروژه ذخیره می‌شوند.",
    )
    if no_project_state(project_id, "موتور قوانین", ""):
        return

    snaps = insights.filter_snapshots(project_id, range_key)
    if not snaps:
        empty_state(
            "برای اجرای قانون داده لازم است",
            "ابتدا یک Snapshot وارد کنید یا بازه زمانی را تغییر دهید.",
            "upload-cloud",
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
    if st.session_state.get("sds_rules_snapshot") not in ids:
        st.session_state["sds_rules_snapshot"] = ids[0]
    snapshot_id = st.selectbox(
        "داده برای اجرای قانون",
        options=ids,
        key="sds_rules_snapshot",
        format_func=lambda sid: labels[sid],
    )
    data = db.load_snapshot(snapshot_id)
    columns = [str(column) for column in data.columns]
    if not columns:
        empty_state("داده ستونی ندارد", "فایل واردشده ساختار قابل استفاده‌ای ندارد.", "database")
        return

    form_col, rules_col = st.columns([1.05, 1.95], gap="large")
    with form_col:
        with st.form("create_rule_form", clear_on_submit=True):
            st.markdown(f'<div class="sds-card-title">{icon("plus", 17)} قانون جدید</div>', unsafe_allow_html=True)
            title = st.text_input("نام قانون *", placeholder="مثلاً عنوان خالی")
            column = st.selectbox("ستون", options=columns)
            operator = st.selectbox("عملگر", options=OPERATORS)
            value = st.text_input("مقدار", placeholder="برای «شامل» متن و برای عددی مقدار عددی")
            priority = st.selectbox("اولویت", options=PRIORITIES, index=1)
            action = st.text_input("اقدام پیشنهادی", placeholder="مثلاً عنوان صفحه را تکمیل کنید")
            submitted = st.form_submit_button("ذخیره قانون", type="primary")
            if submitted:
                if not title.strip():
                    st.error("نام قانون الزامی است.")
                else:
                    db.add_record(
                        project_id,
                        "rule",
                        {
                            "title": title.strip(),
                            "col": column,
                            "op": operator,
                            "val": value,
                            "priority": priority,
                            "action": action.strip(),
                        },
                    )
                    st.success("قانون ذخیره شد.")
                    st.rerun()

    with rules_col:
        rules = db.records(project_id, "rule")
        st.markdown(
            f'<div class="sds-card-title">{icon("scale", 17)} قوانین ذخیره‌شده '
            f'<span class="sds-badge sds-badge-neutral" style="margin-inline-start:6px">{len(rules)}</span></div>',
            unsafe_allow_html=True,
        )
        if not rules:
            empty_state(
                "هنوز قانونی تعریف نشده است",
                "از فرم سمت راست اولین قانون را بسازید. قانون‌ها روی Snapshot انتخاب‌شده اجرا می‌شوند.",
                "scale",
            )
        else:
            rules_df = pd.DataFrame(
                [
                    {
                        "شناسه": rule["id"],
                        "نام قانون": rule.get("title", ""),
                        "ستون": rule.get("col", ""),
                        "عملگر": rule.get("op", ""),
                        "مقدار": rule.get("val", ""),
                        "اولویت": rule.get("priority", ""),
                        "اقدام پیشنهادی": rule.get("action", ""),
                    }
                    for rule in rules
                ]
            )
            render_table(rules_df, key="rules_list", project_id=project_id, page_size=10, searchable=False)

    if not rules:
        help_box(
            [
                ("این ابزار چه می‌کند؟", "قانون‌های تک‌شرطی می‌سازد و آن‌ها را روی داده انتخاب‌شده اجرا می‌کند."),
                ("چه داده‌ای نیاز دارد؟", "یک Snapshot ذخیره‌شده و نام ستون موجود در آن."),
                ("محدودیت‌ها", "ترکیب AND/OR، استثناها، وزن‌دهی و اولویت‌بندی پیشرفته در فاز ۸ اضافه می‌شوند."),
            ]
        )
        return

    st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sds-card-title" style="margin-bottom:8px">{icon("play", 17)} نتیجه اجرای قوانین روی Snapshot انتخاب‌شده</div>', unsafe_allow_html=True)
    result_tables: dict[str, pd.DataFrame] = {}
    for rule in rules:
        column = rule.get("col")
        title = rule.get("title") or f"قانون #{rule['id']}"
        if column not in data.columns:
            st.warning(f"قانون «{title}» اجرا نشد: ستون «{column}» در این Snapshot وجود ندارد.")
            continue
        series = data[column]
        operator = rule.get("op")
        value = rule.get("val", "")
        mask = None
        if operator in ("بزرگتر", "کوچکتر"):
            try:
                numeric = ingest_lib.num(series)
                threshold = float(str(value).replace("٬", "").replace(",", ""))
                mask = numeric > threshold if operator == "بزرگتر" else numeric < threshold
            except ValueError:
                st.warning(f"مقدار عددی نامعتبر برای قانون «{title}»: {value}")
                continue
        elif operator == "برابر":
            mask = series.astype(str).str.strip().eq(str(value).strip())
        elif operator == "شامل":
            mask = series.astype(str).str.contains(str(value), case=False, regex=False, na=False)
        if mask is None:
            continue
        result = data[mask]
        result_tables[f"{title} #{rule['id']}"] = result
        priority = rule.get("priority", "")
        tone = {"بالا": "danger", "متوسط": "warning", "پایین": "info"}.get(priority, "neutral")
        with st.expander(f"{title} — {len(result)} ردیف", expanded=True):
            st.markdown(
                f'<div class="sds-page-meta" style="margin-bottom:8px">{badge(f"اولویت: {priority}", tone)}'
                f'<span class="sds-muted">اقدام پیشنهادی: {rule.get("action") or "—"}</span></div>',
                unsafe_allow_html=True,
            )
            render_table(
                result,
                key=f"rule_result_{rule['id']}_{snapshot_id}",
                project_id=project_id,
                page_size=25,
                empty_title="هیچ ردیفی با این قانون مطابقت ندارد",
                empty_text="مقدار، عملگر یا ستون قانون را بررسی کنید.",
            )

    if result_tables:
        st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
        download_buttons(result_tables, key_prefix=f"rules_{snapshot_id}")

    help_box(
        [
            ("این ابزار چه می‌کند؟", "قوانین تک‌شرطی ذخیره‌شده را روی Snapshot انتخاب‌شده اجرا می‌کند و ردیف‌های منطبق را نشان می‌دهد."),
            ("چه داده‌ای نیاز دارد؟", "نام ستون، عملگر (بزرگتر، کوچکتر، برابر، شامل) و مقدار. عملگرهای عددی مقدار عددی می‌خواهند."),
            ("نتیجه چه معنایی دارد؟", "هر جدول ردیف‌های منطبق با آن قانون است و اولویت و اقدام پیشنهادی قانون در بالای جدول نمایش داده می‌شود."),
            ("محدودیت‌ها", "موتور قوانین کامل با شرط‌های ترکیبی، استثنا، وزن و دسته‌بندی در فاز ۸ پیاده‌سازی می‌شود."),
            ("خطاهای رایج", "اگر ستون در Snapshot نباشد یا مقدار عددی نامعتبر باشد، همان قانون با پیام واضح رد می‌شود و بقیه قوانین اجرا می‌شوند."),
        ]
    )

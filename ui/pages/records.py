"""Record pages for content briefs, experiments and the team knowledge base."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import db
from ui.components import (
    download_buttons,
    empty_state,
    help_box,
    page_header,
    render_table,
)
from ui.pages.common import no_project_state

STATUS_OPTIONS = [
    "جدید",
    "در انتظار بررسی",
    "در حال انجام",
    "انجام‌شده",
    "نیازمند بررسی مجدد",
    "نادیده گرفته‌شده",
    "در انتظار",
    "نیازمند بررسی",
    "تأییدشده",
]
PRIORITY_OPTIONS = ["بالا", "متوسط", "پایین"]


def _render_record_page(
    kind: str,
    title: str,
    subtitle: str,
    prefs: dict,
    page: str,
    project_id: int | None,
    projects: list[dict],
    range_key: str,
) -> None:
    page_header(title, subtitle)
    if no_project_state(project_id, title, ""):
        return

    with st.form(f"record_form_{kind}", clear_on_submit=True):
        st.markdown(f'<div class="sds-card-title">ثبت {title}</div>', unsafe_allow_html=True)
        title_value = st.text_input("عنوان *")
        url = st.text_input("URL مرتبط", placeholder="https://example.com/page/")
        text = st.text_area("شرح / فرضیه / ساختار / راه‌حل")
        col1, col2, col3 = st.columns(3)
        with col1:
            owner = st.text_input("مسئول")
        with col2:
            priority = st.selectbox("اولویت", options=PRIORITY_OPTIONS, index=1)
        with col3:
            status = st.selectbox("وضعیت", options=STATUS_OPTIONS[:6])
        due = st.date_input("موعد")
        submitted = st.form_submit_button("ثبت", type="primary")
        if submitted:
            if not title_value.strip():
                st.error("عنوان الزامی است.")
            else:
                db.add_record(
                    project_id,
                    kind,
                    {
                        "title": title_value.strip(),
                        "url": url.strip(),
                        "text": text.strip(),
                        "owner": owner.strip(),
                        "priority": priority,
                        "status": status,
                        "due": str(due),
                    },
                )
                st.success("رکورد ذخیره شد.")
                st.rerun()

    records = db.records(project_id, kind)
    if not records:
        empty_state(
            f"هنوز رکوردی در «{title}» ثبت نشده است",
            "از فرم بالا اولین رکورد را ثبت کنید. رکوردهای دارای URL در پرونده همان URL هم نمایش داده می‌شوند.",
            "notebook-pen",
        )
    else:
        table = pd.DataFrame(
            [
                {
                    "شناسه": record["id"],
                    "عنوان": record.get("title", ""),
                    "URL": record.get("url", ""),
                    "مسئول": record.get("owner", ""),
                    "اولویت": record.get("priority", ""),
                    "وضعیت": record.get("status", ""),
                    "موعد": record.get("due", ""),
                    "شرح": record.get("text", ""),
                    "تاریخ ثبت": str(record.get("created", ""))[:16].replace("T", " "),
                }
                for record in records
            ]
        )
        render_table(table, key=f"records_{kind}", project_id=project_id, page_size=25)
        download_buttons({title: table}, key_prefix=f"records_{kind}")

        record_map = {record["id"]: record for record in records}
        rid = st.selectbox(
            "رکورد برای تغییر وضعیت",
            options=list(record_map.keys()),
            format_func=lambda record_id: f"#{record_id} — {record_map[record_id].get('title') or 'بدون عنوان'}",
            key=f"sds_{kind}_rid",
        )
        row = record_map[rid]
        status_options = list(STATUS_OPTIONS)
        if row.get("status") and row.get("status") not in status_options:
            status_options.append(row.get("status"))
        new_status = st.selectbox(
            "وضعیت جدید",
            options=status_options,
            index=status_options.index(row.get("status")) if row.get("status") in status_options else 0,
            key=f"sds_{kind}_new_status_{rid}",
        )
        if st.button("به‌روزرسانی وضعیت", key=f"sds_{kind}_update_{rid}"):
            row["status"] = new_status
            payload = {key: value for key, value in row.items() if key not in ("id", "created")}
            db.execute(
                "UPDATE records SET payload=? WHERE id=? AND project=?",
                (json.dumps(payload, ensure_ascii=False), rid, project_id),
            )
            st.success("وضعیت به‌روزرسانی شد.")
            st.rerun()

    help_box(
        [
            ("این بخش چه می‌کند؟", f"رکوردهای «{title}» را برای پروژه فعال ثبت و وضعیت آن‌ها را پیگیری می‌کند."),
            ("چه داده‌ای لازم است؟", "عنوان الزامی است؛ URL، شرح، مسئول، اولویت، وضعیت و موعد اختیاری‌اند."),
            ("نتیجه چه معنایی دارد؟", "هر رکورد در جدول نمایش داده می‌شود، خروجی Excel/Word/CSV دارد و در صورت داشتن URL در پرونده URL دیده می‌شود."),
            ("محدودیت‌ها", "این فرم عمومی است؛ گردش‌کار اختصاصی بریف، آزمایش کنترل‌شده و Kanban در فازهای ۹ و ۱۰ تکمیل می‌شوند."),
        ]
    )


def render_brief(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    _render_record_page(
        "brief",
        "بریف محتوا",
        "ساختار، هدف و راهنمای محتوایی صفحات را برای تیم محتوا ثبت کنید.",
        prefs,
        page,
        project_id,
        projects,
        range_key,
    )


def render_experiments(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    _render_record_page(
        "experiment",
        "آزمایش‌ها",
        "فرضیه‌ها و آزمایش‌های سئو را ثبت کنید تا نتیجه آن‌ها قابل پیگیری باشد.",
        prefs,
        page,
        project_id,
        projects,
        range_key,
    )


def render_knowledge(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    _render_record_page(
        "knowledge",
        "بانک دانش",
        "راه‌حل‌ها، آموخته‌ها و الگوهای تکرارشدنی تیم را ثبت کنید.",
        prefs,
        page,
        project_id,
        projects,
        range_key,
    )

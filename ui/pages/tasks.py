"""SEO task management (table view and status updates; Kanban in phase 9)."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import db
from services import insights
from ui.components import (
    badge,
    download_buttons,
    empty_state,
    help_box,
    page_header,
    render_table,
)
from ui.pages.common import no_project_state
from ui.pages.records import PRIORITY_OPTIONS, STATUS_OPTIONS

FILTER_LABELS = {
    "all": "همه وظایف",
    "open": "وظایف باز",
    "جدید": "جدید",
    "در حال انجام": "در حال انجام",
    "انجام‌شده": "انجام‌شده",
    "نادیده گرفته‌شده": "نادیده گرفته‌شده",
}


def _task_frame(tasks: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "شناسه": task["id"],
                "عنوان": task.get("title", ""),
                "URL": task.get("url", ""),
                "مسئول": task.get("owner", ""),
                "اولویت": task.get("priority", ""),
                "وضعیت": task.get("status", ""),
                "موعد": task.get("due", ""),
                "شرح": task.get("text", ""),
                "تاریخ ثبت": str(task.get("created", ""))[:16].replace("T", " "),
            }
            for task in tasks
        ]
    )


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "وظایف سئو",
        "وظایف تیم را ثبت کنید، وضعیت آن‌ها را به‌روز نگه دارید و وظایف باز یا عقب‌افتاده را ببینید.",
    )
    if no_project_state(project_id, "وظایف سئو", ""):
        return

    qp_status = st.query_params.get("status")
    if qp_status and st.session_state.get("sds_task_filter_applied") != qp_status:
        st.session_state["sds_task_filter"] = qp_status if qp_status in FILTER_LABELS else "all"
        st.session_state["sds_task_filter_applied"] = qp_status
    st.session_state.setdefault("sds_task_filter", "all")
    if st.session_state.get("sds_task_filter") not in FILTER_LABELS:
        st.session_state["sds_task_filter"] = "all"

    with st.form("task_form", clear_on_submit=True):
        st.markdown('<div class="sds-card-title">ثبت وظیفه جدید</div>', unsafe_allow_html=True)
        title_value = st.text_input("عنوان *")
        url = st.text_input("URL مرتبط", placeholder="https://example.com/page/")
        text = st.text_area("شرح / پیشنهاد اصلاح")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            owner = st.text_input("مسئول")
        with col2:
            priority = st.selectbox("اولویت", options=PRIORITY_OPTIONS, index=1)
        with col3:
            status = st.selectbox("وضعیت", options=STATUS_OPTIONS[:6])
        with col4:
            due = st.date_input("موعد")
        submitted = st.form_submit_button("ثبت وظیفه", type="primary")
        if submitted:
            if not title_value.strip():
                st.error("عنوان وظیفه الزامی است.")
            else:
                db.add_record(
                    project_id,
                    "task",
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
                st.success("وظیفه ثبت شد.")
                st.rerun()

    all_tasks = db.records(project_id, "task")
    filter_key = st.selectbox(
        "فیلتر وضعیت",
        options=list(FILTER_LABELS.keys()),
        format_func=lambda key: FILTER_LABELS[key],
        key="sds_task_filter",
    )
    if filter_key == "all":
        tasks = all_tasks
    elif filter_key == "open":
        tasks = [task for task in all_tasks if str(task.get("status", "")) not in insights.DONE_STATUSES]
    else:
        tasks = [task for task in all_tasks if str(task.get("status", "")) == filter_key]

    open_count = len([task for task in all_tasks if str(task.get("status", "")) not in insights.DONE_STATUSES])
    st.markdown(
        f'<div class="sds-page-meta">'
        f'{badge(f"{len(all_tasks)} وظیفه ثبت‌شده", "neutral")}'
        f'{badge(f"{open_count} وظیفه باز", "info")}'
        f'{badge(f"{len(tasks)} نتیجه در فیلتر فعلی", "neutral")}'
        "</div>",
        unsafe_allow_html=True,
    )

    if not tasks:
        empty_state(
            "وظیفه‌ای در این فیلتر وجود ندارد",
            "فیلتر وضعیت را تغییر دهید یا از فرم بالا وظیفه جدید ثبت کنید.",
            "list-checks",
        )
    else:
        table = _task_frame(tasks)
        render_table(table, key="tasks_table", project_id=project_id, page_size=25)
        download_buttons({"وظایف": table}, key_prefix="tasks")

    if all_tasks:
        record_map = {task["id"]: task for task in all_tasks}
        st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
        rid = st.selectbox(
            "وظیفه برای تغییر وضعیت",
            options=list(record_map.keys()),
            format_func=lambda task_id: f"#{task_id} — {record_map[task_id].get('title') or 'بدون عنوان'}",
            key="sds_task_rid",
        )
        row = record_map[rid]
        status_options = list(STATUS_OPTIONS)
        if row.get("status") and row.get("status") not in status_options:
            status_options.append(row.get("status"))
        new_status = st.selectbox(
            "وضعیت جدید",
            options=status_options,
            index=status_options.index(row.get("status")) if row.get("status") in status_options else 0,
            key=f"sds_task_new_status_{rid}",
        )
        if st.button("به‌روزرسانی وضعیت", key=f"sds_task_update_{rid}"):
            row["status"] = new_status
            payload = {key: value for key, value in row.items() if key not in ("id", "created")}
            db.execute(
                "UPDATE records SET payload=? WHERE id=? AND project=?",
                (json.dumps(payload, ensure_ascii=False), rid, project_id),
            )
            st.success("وضعیت وظیفه به‌روزرسانی شد.")
            st.rerun()

    help_box(
        [
            ("این ابزار چه می‌کند؟", "وظایف سئو را ثبت می‌کند، فیلتر وضعیت دارد و امکان تغییر وضعیت را فراهم می‌کند. وظایف عقب‌افتاده در اعلان‌های هدر نمایش داده می‌شوند."),
            ("چه داده‌ای نیاز دارد؟", "عنوان الزامی است؛ URL، شرح، مسئول، اولویت، وضعیت و موعد اختیاری‌اند."),
            ("وضعیت‌ها", "جدید، در انتظار بررسی، در حال انجام، انجام‌شده، نیازمند بررسی مجدد و نادیده گرفته‌شده. وضعیت‌های قدیمی داده‌های قبلی هم حفظ شده‌اند."),
            ("محدودیت‌ها", "نمای Kanban، اتصال خودکار از مشکل به وظیفه، جلوگیری از تکرار وظیفه و تأیید رفع مشکل در فاز ۹ اضافه می‌شوند."),
            ("خروجی", "جدول وظایف را می‌توانید به Excel، Word یا CSV بگیرید."),
        ]
    )

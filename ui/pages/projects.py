"""Project management (phase 1: create, list and switch; full CRUD in phase 2)."""
from __future__ import annotations

import streamlit as st

import db
from ui.components import badge, empty_state, esc, help_box, page_header
from ui.icons import icon
from ui.navigation import build_url


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "مدیریت پروژه‌ها",
        "هر سایت یک پروژه مستقل با داده‌ها، تنظیمات و گزارش‌های جداگانه است.",
    )
    form_col, list_col = st.columns([1.05, 1.95], gap="large")
    with form_col:
        with st.form("create_project_form", clear_on_submit=True):
            st.markdown(f'<div class="sds-card-title">{icon("plus", 17)} ساخت پروژه جدید</div>', unsafe_allow_html=True)
            st.caption("اطلاعات پایه پروژه را وارد کنید. اطلاعات تکمیلی و ویرایش کامل در فاز ۲ اضافه می‌شود.")
            name = st.text_input("نام پروژه *", placeholder="مثلاً فروشگاه نمونه")
            domain = st.text_input("دامنه اصلی", placeholder="example.com")
            client = st.text_input("کارفرما / تیم", placeholder="اختیاری")
            submitted = st.form_submit_button("ایجاد پروژه", type="primary")
            if submitted:
                clean_name = name.strip()
                if not clean_name:
                    st.error("نام پروژه الزامی است.")
                else:
                    clean_domain = domain.strip().lower()
                    clean_domain = clean_domain.replace("https://", "").replace("http://", "").strip("/")
                    new_id = db.execute(
                        "INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)",
                        (clean_name, clean_domain, client.strip(), db.now()),
                    )
                    st.session_state["sds_project"] = new_id
                    st.session_state["sds_project_select"] = new_id
                    st.query_params["project"] = str(new_id)
                    st.success("پروژه ساخته شد.")
                    st.rerun()

    with list_col:
        st.markdown(
            f'<div class="sds-card">{icon("folder-kanban", 17)} پروژه‌های موجود '
            f'<span class="sds-badge sds-badge-neutral" style="margin-inline-start:6px">{len(projects)}</span></div>',
            unsafe_allow_html=True,
        )
        if not projects:
            empty_state(
                "هنوز پروژه‌ای ساخته نشده است",
                "از فرم سمت راست یک پروژه بسازید. پس از ساخت، می‌توانید داده وارد کنید.",
                "folder-kanban",
            )
        else:
            rows = []
            for project in projects:
                active = project["id"] == project_id
                href = build_url(page="dashboard", project_id=project["id"])
                active_badge = badge("پروژه فعال", "success", "check-circle") if active else badge("غیرفعال", "neutral")
                rows.append(
                    f'<tr><td><strong>{esc(project.get("name"))}</strong>'
                    f'<div class="sds-muted">شناسه: <span class="sds-ltr">#{project["id"]}</span></div></td>'
                    f'<td><span class="sds-ltr">{esc(project.get("domain") or "—")}</span></td>'
                    f'<td>{esc(project.get("client") or "—")}</td>'
                    f'<td><span class="sds-ltr">{esc(str(project.get("created") or "")[:16].replace("T", " "))}</span></td>'
                    f"<td>{active_badge}</td>"
                    f'<td><a class="sds-url-link" href="{esc(href)}" target="_self">باز کردن داشبورد</a></td></tr>'
                )
            st.markdown(
                '<div class="sds-table-wrap" style="max-height:none"><table class="sds-table">'
                "<thead><tr><th>نام پروژه</th><th>دامنه</th><th>کارفرما</th><th>تاریخ ایجاد</th><th>وضعیت</th><th></th></tr></thead>"
                f'<tbody>{"".join(rows)}</tbody></table></div>',
                unsafe_allow_html=True,
            )
            st.caption("داده‌های پروژه‌ها با هم ترکیب نمی‌شوند مگر در جست‌وجوی سراسری که کاربر «همه پروژه‌ها» را انتخاب کند.")

    help_box(
        [
            ("این بخش چه می‌کند؟", "پروژه‌های مستقل را می‌سازد و امکان جابه‌جایی بین آن‌ها را فراهم می‌کند."),
            ("چه داده‌ای لازم است؟", "نام پروژه الزامی است؛ دامنه و کارفرما اختیاری‌اند."),
            ("محدودیت فعلی", "ویرایش، آرشیو، خروجی پروژه و حذف با تأیید در فاز ۲ اضافه می‌شوند. پروژه‌های قبلی و داده‌های آن‌ها دست‌نخورده باقی می‌مانند."),
        ]
    )

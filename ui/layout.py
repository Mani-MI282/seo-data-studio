"""UI shell — native Streamlit only (no raw HTML content blocks)."""

from __future__ import annotations

from typing import Optional

import streamlit as st

from .nav import ALL_NAV_IDS, WORKSPACES, label_for
from .theme import get_theme_mode, set_theme_mode


def render_sidebar(projects, active_project_id, current_nav):
    if current_nav not in ALL_NAV_IDS:
        current_nav = "dashboard"
    with st.sidebar:
        st.markdown("### SEO Data Studio")
        st.caption("Operations Console")
        st.divider()
        project_id = active_project_id
        st.caption("پروژه")
        if projects:
            labels = {r["id"]: f"{r['name']}" + (f" · {r['domain']}" if r.get("domain") else "") for r in projects}
            ids = [r["id"] for r in projects]
            idx = ids.index(active_project_id) if active_project_id in ids else 0
            project_id = st.selectbox(
                "پروژه",
                ids,
                index=idx,
                format_func=lambda x: labels.get(x, str(x)),
                label_visibility="collapsed",
                key="sidebar_project",
            )
        else:
            st.caption("پروژه‌ای نیست")
        with st.expander("پروژه جدید", expanded=not projects):
            with st.form("new_project_form"):
                name = st.text_input("نام")
                domain = st.text_input("دامنه")
                client = st.text_input("کارفرما")
                if st.form_submit_button("ایجاد", use_container_width=True) and name and name.strip():
                    st.session_state["_pending_project"] = {
                        "name": name.strip(),
                        "domain": (domain or "").strip(),
                        "client": (client or "").strip(),
                    }
        st.divider()
        nav_id = current_nav
        for group in WORKSPACES:
            st.caption(group["label"])
            for item in group["items"]:
                active = item["id"] == current_nav
                if st.button(
                    f"{item['icon']}  {item['label']}",
                    key=f"navbtn_{item['id']}",
                    use_container_width=True,
                    type="primary" if active else "secondary",
                ):
                    st.session_state["nav"] = item["id"]
                    st.rerun()
        st.divider()
        st.caption("ظاهر")
        theme = st.selectbox(
            "تم",
            ["dark", "light"],
            index=0 if get_theme_mode() == "dark" else 1,
            format_func=lambda x: "تیره" if x == "dark" else "روشن",
            key="theme_select",
            label_visibility="collapsed",
        )
        set_theme_mode(theme)
        st.caption("v10 · native UI")
    return project_id, st.session_state.get("nav", nav_id)


def render_topbar(project_name, domain="", nav_id="dashboard", unread=0, job_hint=""):
    page = label_for(nav_id)
    c1, c2 = st.columns([2, 3])
    with c1:
        st.markdown(f"**{project_name or 'بدون پروژه'}**")
        if domain:
            st.caption(domain)
    with c2:
        bits = [page]
        if unread:
            bits.append(f"{unread} اعلان")
        if job_hint:
            bits.append(job_hint)
        st.caption(" · ".join(bits))


def render_header(project_name, subtitle="", badge="", badge_kind="info"):
    st.markdown(f"## {project_name}")
    if subtitle:
        st.caption(subtitle)
    if badge:
        st.info(badge) if badge_kind == "info" else st.warning(badge)


# Persian labels for the real stages written by crawler.worker / crawler.engine.
JOB_STAGE_LABELS = {
    "queue": "در صف",
    "fetch": "دریافت صفحه",
    "parse": "تحلیل HTML",
    "save": "ذخیره نتایج",
    "done": "تمام",
    "failed": "ناموفق",
}


def render_job_dock(job: Optional[dict]) -> None:
    if not job:
        return
    status = job.get("status") or ""
    if status not in ("queued", "running", "cancelling"):
        return
    prog = job.get("progress") or {}
    done = prog.get("done") or 0
    total = (job.get("config") or {}).get("max_pages") or 0
    url = (prog.get("url") or job.get("start_url") or "")[:100]
    stage = JOB_STAGE_LABELS.get(job.get("stage") or "", "")
    stage_part = f" · مرحله: {stage}" if stage else ""
    st.info(f"خزش {status}: {done}/{total or '—'}{stage_part} — {url}")


def page_title(title: str, caption: str = "") -> None:
    st.markdown(f"### {title}")
    if caption:
        st.caption(caption)


def metric_card(title, value, hint="", tone="", progress=None):
    st.metric(title, value, delta=hint or None)


def empty_state(message: str, action_hint: str = "") -> None:
    st.info(message)
    if action_hint:
        st.caption(action_hint)


def action_row(items: list[dict]) -> None:
    if not items:
        return
    for i, it in enumerate(items, 1):
        title = str(it.get("title") or "")
        detail = str(it.get("detail") or "")
        with st.container(border=True):
            a, b = st.columns([0.1, 0.9])
            with a:
                st.markdown(f"**{i}**")
            with b:
                st.markdown(f"**{title}**")
                if detail:
                    st.caption(detail)

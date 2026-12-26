"""Professional product shell: sidebar, header, job dock, cards."""
from __future__ import annotations

import html
from typing import Any, Optional

import streamlit as st

from .nav import WORKSPACES, ALL_NAV_IDS, label_for, workspace_for
from .theme import get_theme_mode, set_theme_mode


def render_sidebar(
    projects: list[dict],
    active_project_id: Optional[int],
    current_nav: str,
) -> tuple[Optional[int], str]:
    if current_nav not in ALL_NAV_IDS:
        current_nav = "dashboard"

    with st.sidebar:
        st.markdown(
            """
            <div class="sds-brand">
              <div class="sds-brand-mark">S</div>
              <div>
                <p class="sds-brand-name">SEO Data Studio</p>
                <p class="sds-brand-sub">Operations Console</p>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        project_id = active_project_id
        st.markdown('<div class="sds-side-label">پروژه</div>', unsafe_allow_html=True)
        if projects:
            labels = {
                r["id"]: f"{r['name']}" + (f" · {r['domain']}" if r.get("domain") else "")
                for r in projects
            }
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
                submitted = st.form_submit_button("ایجاد", use_container_width=True)
                if submitted and name and name.strip():
                    st.session_state["_pending_project"] = {
                        "name": name.strip(),
                        "domain": (domain or "").strip(),
                        "client": (client or "").strip(),
                    }

        st.markdown('<div class="sds-side-sep"></div>', unsafe_allow_html=True)

        nav_id = current_nav
        for group in WORKSPACES:
            st.markdown(
                f'<div class="sds-side-label">{group["label"]}</div>',
                unsafe_allow_html=True,
            )
            for item in group["items"]:
                is_active = item["id"] == current_nav
                label = f"{item['icon']}  {item['label']}"
                if st.button(
                    label,
                    key=f"navbtn_{item['id']}",
                    use_container_width=True,
                    type="primary" if is_active else "secondary",
                ):
                    nav_id = item["id"]
                    st.session_state["nav"] = nav_id
                    st.rerun()

        st.markdown('<div class="sds-side-sep"></div>', unsafe_allow_html=True)
        st.markdown('<div class="sds-side-label">ظاهر</div>', unsafe_allow_html=True)
        theme = st.selectbox(
            "تم",
            ["dark", "light"],
            index=0 if get_theme_mode() == "dark" else 1,
            format_func=lambda x: "تیره" if x == "dark" else "روشن",
            key="theme_select",
            label_visibility="collapsed",
        )
        set_theme_mode(theme)
        st.markdown(
            '<div class="sds-side-foot">Console · v2 shell</div>',
            unsafe_allow_html=True,
        )

    return project_id, st.session_state.get("nav", nav_id)


def render_topbar(
    project_name: str,
    domain: str = "",
    nav_id: str = "dashboard",
    unread: int = 0,
    job_hint: str = "",
) -> None:
    page = html.escape(label_for(nav_id))
    ws = html.escape(workspace_for(nav_id))
    project_name = html.escape(project_name or "")
    domain = html.escape(domain or "")
    job_hint = html.escape(job_hint or "")
    bits = [
        f'<span class="sds-top-pill">{page}</span>',
        f'<span class="sds-top-muted">{ws}</span>',
    ]
    if unread:
        bits.append(f'<span class="sds-top-badge">{unread} اعلان</span>')
    if job_hint:
        bits.append(f'<span class="sds-top-job">{job_hint}</span>')
    sub = domain or "بدون دامنه"
    st.markdown(
        f"""
        <div class="sds-topbar">
          <div class="sds-topbar-main">
            <div class="sds-topbar-title">{project_name or "بدون پروژه"}</div>
            <div class="sds-topbar-sub sds-ltr">{sub}</div>
          </div>
          <div class="sds-topbar-meta">{''.join(bits)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_header(
    project_name: str,
    subtitle: str = "",
    badge: str = "",
    badge_kind: str = "info",
) -> None:
    badge_html = f'<span class="sds-badge sds-badge-{badge_kind}">{badge}</span>' if badge else ""
    sub = f'<p class="sds-header-sub">{subtitle}</p>' if subtitle else ""
    st.markdown(
        f"""
        <div class="sds-header">
          <div>
            <p class="sds-header-title">{project_name}</p>
            {sub}
          </div>
          <div>{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_job_dock(job: Optional[dict]) -> None:
    if not job:
        return
    status = job.get("status") or ""
    if status not in ("queued", "running", "cancelling", "completed", "failed"):
        return
    # only sticky for active states; completed shows briefly via session
    if status not in ("queued", "running", "cancelling") and not st.session_state.get("show_job_dock"):
        if status in ("completed", "failed"):
            pass
        else:
            return
    prog = job.get("progress") or {}
    done = prog.get("done") or 0
    total = (job.get("config") or {}).get("max_pages") or 0
    url = (prog.get("url") or job.get("start_url") or "")[:80]
    label = {
        "queued": "در صف",
        "running": "در حال خزش",
        "cancelling": "در حال توقف",
        "completed": "خزش تمام شد",
        "failed": "خزش ناموفق",
    }.get(status, status)
    pct = int(min(100, (float(done) / float(total) * 100))) if total else 0
    st.markdown(
        f"""
        <div class="sds-jobdock">
          <div class="sds-jobdock-left">
            <span class="sds-jobdock-dot sds-jobdock-dot-{status}"></span>
            <strong>{label}</strong>
            <span class="sds-top-muted">{done}/{total or '—'}</span>
            <span class="sds-ltr sds-top-muted">{url}</span>
          </div>
          <div class="sds-jobdock-bar"><span style="width:{pct}%"></span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_title(title: str, caption: str = "") -> None:
    st.markdown(f"### {title}")
    if caption:
        st.caption(caption)


def metric_card(
    title: str,
    value: Any,
    hint: str = "",
    tone: str = "",
    progress: Optional[float] = None,
) -> None:
    tone_cls = f" {tone}" if tone else ""
    progress_html = ""
    if progress is not None:
        pct = max(0, min(100, float(progress)))
        progress_html = f'<div class="sds-progress"><span style="width:{pct}%"></span></div>'
    hint_html = f'<div class="sds-card-hint">{hint}</div>' if hint else ""
    st.markdown(
        f"""
        <div class="sds-card">
          <div class="sds-card-title">{title}</div>
          <div class="sds-card-value{tone_cls}">{value}</div>
          {hint_html}
          {progress_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(message: str, action_hint: str = "") -> None:
    with st.container(border=True):
        st.info(message)
        if action_hint:
            st.caption(action_hint)


def action_row(items: list[dict]) -> None:
    """Native Streamlit cards — no raw HTML dump risk."""
    if not items:
        return
    for i, it in enumerate(items, 1):
        title = str(it.get("title") or "")
        detail = str(it.get("detail") or "")
        tone = it.get("tone") or "info"
        icon = {"danger": "🔴", "warning": "🟡", "info": "🔵", "success": "🟢"}.get(tone, "🔵")
        with st.container(border=True):
            c1, c2 = st.columns([0.12, 0.88])
            with c1:
                st.markdown(f"### {i}")
            with c2:
                st.markdown(f"{icon} **{title}**")
                if detail:
                    st.caption(detail)

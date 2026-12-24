"""Application shell: preferences bootstrap, sidebar, header and global search."""
from __future__ import annotations

from html import escape

import streamlit as st

import db
from services import insights, search
from ui import APP_NAME, APP_TAGLINE, APP_VERSION
from ui.icons import icon
from ui.navigation import (
    DEFAULT_PAGE,
    PAGES,
    build_url,
    nav_url,
    next_theme,
    visible_groups,
)
from ui.theme import THEME_ICONS, THEME_LABELS


def _esc(value) -> str:
    return escape(str(value), quote=True)


def bootstrap_preferences() -> dict:
    """Load saved preferences and apply one-shot URL toggles (theme/sidebar)."""
    prefs = db.get_preferences()
    changed = False
    theme = st.query_params.get("theme")
    if theme in THEME_LABELS and theme != prefs.get("theme"):
        prefs["theme"] = theme
        changed = True
    sidebar = st.query_params.get("sidebar")
    if sidebar in ("0", "1"):
        collapsed = sidebar == "1"
        if collapsed != bool(prefs.get("sidebar_collapsed")):
            prefs["sidebar_collapsed"] = collapsed
            changed = True
    if changed:
        prefs = db.save_preferences(prefs)
    dirty = False
    for key in ("theme", "sidebar"):
        if key in st.query_params:
            del st.query_params[key]
            dirty = True
    if dirty:
        st.rerun()
    st.session_state["sds_compact_tables"] = bool(prefs.get("compact_tables"))
    return prefs


def resolve_project(prefs: dict, projects: list[dict]) -> int | None:
    valid = {project["id"] for project in projects}
    candidate = None
    qp_project = st.query_params.get("project")
    if qp_project and str(qp_project).isdigit() and int(qp_project) in valid:
        candidate = int(qp_project)
    elif st.session_state.get("sds_project") in valid:
        candidate = st.session_state.get("sds_project")
    elif prefs.get("default_project") in valid:
        candidate = prefs.get("default_project")
    elif projects:
        candidate = projects[0]["id"]
    st.session_state["sds_project"] = candidate
    st.session_state["sds_project_select"] = candidate
    return candidate


def resolve_page(prefs: dict) -> str:
    page = st.query_params.get("page")
    if page in PAGES:
        return page
    default = prefs.get("default_page") or DEFAULT_PAGE
    return default if default in PAGES else DEFAULT_PAGE


def resolve_range() -> str:
    qp_range = st.query_params.get("range")
    if qp_range in insights.RANGE_OPTIONS:
        value = qp_range
    elif st.session_state.get("sds_range") in insights.RANGE_OPTIONS:
        value = st.session_state.get("sds_range")
    else:
        value = "all"
    st.session_state["sds_range"] = value
    st.session_state["sds_range_select"] = value
    return value


def _on_project_change() -> None:
    value = st.session_state.get("sds_project_select")
    st.session_state["sds_project"] = value
    for key in ("snapshot", "url", "issue", "priority", "filter", "status"):
        if key in st.query_params:
            del st.query_params[key]
    if value is None:
        if "project" in st.query_params:
            del st.query_params["project"]
    else:
        st.query_params["project"] = str(value)


def _on_range_change() -> None:
    value = st.session_state.get("sds_range_select") or "all"
    st.session_state["sds_range"] = value
    if value == "all":
        if "range" in st.query_params:
            del st.query_params["range"]
    else:
        st.query_params["range"] = value


def _clear_search() -> None:
    st.session_state["sds_search"] = ""


def render_sidebar(prefs: dict, page: str, project_id: int | None, projects: list[dict]) -> None:
    collapsed = bool(prefs.get("sidebar_collapsed"))
    project = next((p for p in projects if p["id"] == project_id), None)
    css_class = "sds-sidebar is-collapsed" if collapsed else "sds-sidebar"

    brand_href = nav_url("dashboard", project_id, collapsed)
    collapse_href = nav_url(page, project_id, not collapsed)
    collapse_icon = "panel-right-open" if collapsed else "panel-right-close"
    collapse_label = "باز کردن منو" if collapsed else "جمع کردن منو"

    if project:
        project_html = (
            f'<div class="sds-project-chip"><span class="sds-project-chip-icon">{icon("folder", 15)}</span>'
            f'<span class="sds-project-chip-text"><strong>{_esc(project.get("name"))}</strong>'
            f'<small>{_esc(project.get("domain") or "بدون دامنه")}</small></span></div>'
        )
    else:
        project_html = (
            f'<div class="sds-project-chip"><span class="sds-project-chip-icon">{icon("folder", 15)}</span>'
            f'<span class="sds-project-chip-text"><strong>بدون پروژه</strong><small>ابتدا پروژه بسازید</small></span></div>'
        )

    groups_html = []
    for group in visible_groups(prefs.get("hidden_pages")):
        items = []
        for item in group["items"]:
            active = " active" if item["key"] == page else ""
            current = ' aria-current="page"' if item["key"] == page else ""
            href = nav_url(item["key"], project_id, collapsed)
            items.append(
                f'<a class="sds-nav-item{active}" href="{_esc(href)}" target="_self" '
                f'title="{_esc(item["help"])}"{current}>'
                f'<span class="sds-nav-icon">{icon(item["icon"], 17)}</span>'
                f'<span class="sds-nav-label">{_esc(item["label"])}</span></a>'
            )
        groups_html.append(
            f'<div class="sds-nav-group"><div class="sds-nav-caption">{_esc(group["title"])}</div>{"".join(items)}</div>'
        )

    sidebar_html = f"""
    <aside class="{css_class}">
      <a class="sds-brand" href="{_esc(brand_href)}" target="_self" title="{_esc(APP_NAME)}">
        <span class="sds-brand-mark">{icon("chart-no-axes-combined", 21)}</span>
        <span class="sds-brand-text">
          <strong>{_esc(APP_NAME)}</strong>
          <small>{_esc(APP_TAGLINE)}</small>
        </span>
      </a>
      <div class="sds-collapse-row">
        <span class="sds-sidebar-tag">Phase 1</span>
        <a class="sds-collapse" href="{_esc(collapse_href)}" target="_self" title="{_esc(collapse_label)}">
          {icon(collapse_icon, 15)}<span class="sds-collapse-label">{_esc(collapse_label)}</span>
        </a>
      </div>
      {project_html}
      <nav aria-label="منوی اصلی">{''.join(groups_html)}</nav>
      <div class="sds-sidebar-footer">
        <span><span class="sds-status-dot"></span>دیتابیس متصل</span>
        <span class="sds-ltr">v{_esc(APP_VERSION)}</span>
      </div>
    </aside>
    """
    st.sidebar.markdown(sidebar_html, unsafe_allow_html=True)


def _notifications_html(items: list[dict], project_id: int | None) -> str:
    if not items:
        return '<p>اعلان جدیدی وجود ندارد. رویدادهای خزش، ورود داده و وظایف عقب‌افتاده اینجا نمایش داده می‌شوند.</p>'
    rows = []
    for item in items:
        href = build_url(page=item["page"], project_id=project_id, **item.get("params", {}))
        time_text = str(item.get("time") or "")[:16].replace("T", " ")
        rows.append(
            f'<a class="sds-notif-item" href="{_esc(href)}" target="_self">'
            f'<span class="sds-notif-icon {_esc(item.get("tone", "info"))}">{icon(item.get("icon", "bell"), 15)}</span>'
            f'<span><span class="sds-notif-title">{_esc(item.get("title"))}</span>'
            f'<span class="sds-notif-meta">{_esc(item.get("meta"))} • <span class="sds-ltr">{_esc(time_text)}</span></span></span></a>'
        )
    return "".join(rows)


def _status_html(activity: list[dict], project_id: int | None, has_project: bool) -> str:
    if not has_project:
        return "<p>برای مشاهده وضعیت پردازش، ابتدا یک پروژه بسازید.</p>"
    if not activity:
        body = "<p>هنوز فعالیتی ثبت نشده است. با ورود داده، آخرین رویدادها اینجا نمایش داده می‌شوند.</p>"
    else:
        body = "".join(
            f'<a class="sds-notif-item" href="{_esc(build_url(page=item["page"], project_id=project_id, **item.get("params", {})))}" target="_self">'
            f'<span class="sds-notif-icon">{icon(item.get("icon", "activity"), 15)}</span>'
            f'<span><span class="sds-notif-title">{_esc(item.get("title"))}</span>'
            f'<span class="sds-notif-meta">{_esc(item.get("meta"))}</span></span></a>'
            for item in activity
        )
    history_href = build_url(page="history", project_id=project_id)
    return (
        '<h4>وضعیت پردازش‌ها</h4>'
        + body
        + '<div class="sds-menu-footer"><span>پردازش پس‌زمینه در فاز ۱۰</span>'
        + f'<a href="{_esc(history_href)}" target="_self">تاریخچه کامل</a></div>'
    )


def _header_actions_html(prefs: dict, page: str, project_id: int | None, range_key: str, has_project: bool) -> str:
    notifications = insights.notifications(project_id, range_key) if project_id else []
    activity = insights.recent_activity(project_id, range_key, limit=3) if project_id else []
    theme = prefs.get("theme", "system")
    if theme not in THEME_LABELS:
        theme = "system"
    target_theme = next_theme(theme)
    theme_href = build_url(page=page, project_id=project_id, theme=target_theme)
    settings_href = build_url(page="settings", project_id=project_id)
    notif_badge = f'<span class="sds-count">{len(notifications)}</span>' if notifications else ""
    status_label = "آماده" if has_project else "بدون پروژه"
    return f"""
    <div class="sds-header-actions">
      <details class="sds-menu">
        <summary class="sds-icon-btn" title="وضعیت پردازش‌ها">
          {icon("activity", 16)}<span class="sds-live-dot"></span><span>{_esc(status_label)}</span>
        </summary>
        <div class="sds-menu-panel">{_status_html(activity, project_id, has_project)}</div>
      </details>
      <details class="sds-menu">
        <summary class="sds-icon-btn" title="اعلان‌ها">
          {icon("bell", 16)}{notif_badge}
        </summary>
        <div class="sds-menu-panel">
          <h4>اعلان‌ها</h4>
          {_notifications_html(notifications, project_id)}
          <div class="sds-menu-footer"><span>رویدادهای واقعی پروژه</span>
          <a href="{_esc(build_url(page="history", project_id=project_id))}" target="_self">تاریخچه</a></div>
        </div>
      </details>
      <a class="sds-icon-btn" href="{_esc(theme_href)}" target="_self" title="تغییر تم به {_esc(THEME_LABELS[target_theme])}">
        {icon(THEME_ICONS[theme], 16)}<span>{_esc(THEME_LABELS[theme])}</span>
      </a>
      <a class="sds-icon-btn" href="{_esc(settings_href)}" target="_self" title="تنظیمات">
        {icon("settings-2", 16)}
      </a>
    </div>
    """


def _search_results_html(result: dict, project_id: int | None, all_projects: bool) -> str:
    if search.total_results(result) == 0:
        return '<div class="sds-empty" style="padding:22px"><div class="sds-empty-title">نتیجه‌ای یافت نشد</div><div class="sds-empty-text">عبارت دیگری را امتحان کنید یا دامنه جست‌وجو را به همه پروژه‌ها تغییر دهید.</div></div>'
    groups = []
    if result["projects"]:
        items = []
        for project in result["projects"]:
            href = build_url(page="dashboard", project_id=project["id"])
            items.append(
                f'<a class="sds-search-result" href="{_esc(href)}" target="_self">{icon("folder", 15)}'
                f'<span>{_esc(project.get("name"))}</span><small class="sds-ltr">{_esc(project.get("domain") or "")}</small></a>'
            )
        groups.append(f'<div class="sds-search-group"><div class="sds-search-group-title">پروژه‌ها</div>{"".join(items)}</div>')
    if result["snapshots"]:
        items = []
        for snapshot in result["snapshots"]:
            href = build_url(page="analysis", project_id=snapshot["project"], snapshot=snapshot["id"])
            meta = insights.KIND_LABELS.get(snapshot.get("kind"), snapshot.get("kind") or "")
            if all_projects:
                meta += f" • {snapshot.get('project')}"
            items.append(
                f'<a class="sds-search-result" href="{_esc(href)}" target="_self">{icon("database", 15)}'
                f'<span>{_esc(snapshot.get("name") or snapshot.get("filename") or "Snapshot")}</span><small>{_esc(meta)}</small></a>'
            )
        groups.append(f'<div class="sds-search-group"><div class="sds-search-group-title">داده‌ها و Snapshotها</div>{"".join(items)}</div>')
    if result["rows"]:
        items = []
        for row in result["rows"]:
            if row.get("url"):
                href = build_url(page="url_profile", project_id=row["project"], url=row["url"])
                icon_name = "file-text"
            else:
                href = build_url(page="analysis", project_id=row["project"], snapshot=row["snapshot_id"])
                icon_name = "database"
            meta = f"{row.get('snapshot_name')} • {row.get('kind_label')}"
            items.append(
                f'<a class="sds-search-result" href="{_esc(href)}" target="_self">{icon(icon_name, 15)}'
                f'<span>{_esc(row.get("label"))}</span><small>{_esc(meta)}</small></a>'
            )
        groups.append(f'<div class="sds-search-group"><div class="sds-search-group-title">ردیف‌های داده</div>{"".join(items)}</div>')
    if result["records"]:
        items = []
        for record in result["records"]:
            href = build_url(page=record["page"], project_id=record["project"], **record.get("params", {}))
            meta = record.get("kind_label", "")
            if all_projects:
                meta += f" • {record.get('project_name', '')}"
            items.append(
                f'<a class="sds-search-result" href="{_esc(href)}" target="_self">{icon("list-checks", 15)}'
                f'<span>{_esc(record.get("title"))}</span><small>{_esc(meta)}</small></a>'
            )
        groups.append(f'<div class="sds-search-group"><div class="sds-search-group-title">وظایف، قوانین و یادداشت‌ها</div>{"".join(items)}</div>')
    return "".join(groups)


def render_search_results(project_id: int | None) -> None:
    query = str(st.session_state.get("sds_search") or "").strip()
    if len(query) < 2:
        return
    with st.container(key="sds_search_results"):
        head_col, toggle_col, close_col = st.columns([4, 1.4, 0.8], vertical_alignment="center")
        head_col.markdown(
            f'<div class="sds-card-title">{icon("search", 17)} نتایج جست‌وجو برای «{_esc(query)}»</div>',
            unsafe_allow_html=True,
        )
        all_projects = toggle_col.toggle("همه پروژه‌ها", key="sds_search_all", value=False)
        close_col.button("بستن", key="sds_search_close", on_click=_clear_search)
        result = search.global_search(project_id, query, all_projects=all_projects)
        st.markdown(_search_results_html(result, project_id, all_projects), unsafe_allow_html=True)


def render_header(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    has_project = project_id is not None and any(p["id"] == project_id for p in projects)
    with st.container(key="sds_header"):
        col_project, col_search, col_range, col_actions = st.columns(
            [2.0, 2.6, 1.2, 2.1], vertical_alignment="bottom"
        )
        with col_project:
            if projects:
                st.selectbox(
                    "پروژه فعال",
                    options=[project["id"] for project in projects],
                    key="sds_project_select",
                    format_func=lambda pid: next((p["name"] for p in projects if p["id"] == pid), str(pid)),
                    on_change=_on_project_change,
                )
            else:
                st.selectbox("پروژه فعال", options=["بدون پروژه"], key="sds_project_select_empty", disabled=True)
        with col_search:
            st.text_input(
                "جست‌وجوی سراسری",
                key="sds_search",
                placeholder="URL، عنوان، کلمه کلیدی، وظیفه یا یادداشت...",
            )
        with col_range:
            st.selectbox(
                "بازه زمانی",
                options=list(insights.RANGE_OPTIONS.keys()),
                key="sds_range_select",
                format_func=lambda key: insights.RANGE_OPTIONS.get(key, key),
                on_change=_on_range_change,
            )
        with col_actions:
            st.markdown(
                _header_actions_html(prefs, page, project_id, range_key, has_project),
                unsafe_allow_html=True,
            )
    render_search_results(project_id)

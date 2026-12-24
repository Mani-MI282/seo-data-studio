"""Page renderers for SEO Data Studio."""
from __future__ import annotations

from ui.pages import (
    analysis,
    backup,
    compare,
    crawler,
    dashboard,
    history,
    ingest,
    projects,
    records,
    reports,
    rules,
    settings,
    simulator,
    tasks,
    url_profile,
)

RENDERERS = {
    "dashboard": dashboard.render,
    "projects": projects.render,
    "ingest": ingest.render,
    "crawler": crawler.render,
    "analysis": analysis.render,
    "url_profile": url_profile.render,
    "compare": compare.render,
    "simulator": simulator.render,
    "rules": rules.render,
    "tasks": tasks.render,
    "reports": reports.render,
    "backup": backup.render,
    "history": history.render,
    "settings": settings.render,
    "brief": records.render_brief,
    "experiments": records.render_experiments,
    "knowledge": records.render_knowledge,
}


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    import streamlit as st

    renderer = RENDERERS.get(page, dashboard.render)
    try:
        renderer(prefs, page, project_id, projects, range_key)
    except Exception as exc:  # pragma: no cover - defensive UI boundary
        st.error("خطایی در اجرای این بخش رخ داد. داده‌های ذخیره‌شده تغییری نکرده‌اند.")
        st.caption(f"جزئیات: {type(exc).__name__}: {exc}")
        with st.expander("نمایش جزئیات فنی برای پیگیری"):
            st.exception(exc)

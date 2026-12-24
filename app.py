"""SEO Data Studio — application entrypoint.

Phase 1 shell: RTL Persian interface, right-hand collapsible sidebar, header
controls, global search, theme/preferences persistence and real-data pages.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

import db
from ui import APP_NAME, theme
from ui import shell
from ui.pages import render as render_page

FAVICON = Path(__file__).resolve().parent / "static" / "favicon.svg"

st.set_page_config(
    page_title=APP_NAME,
    page_icon=str(FAVICON) if FAVICON.exists() else "📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

try:
    db.init()
except Exception as exc:  # pragma: no cover - startup boundary
    st.error("راه‌اندازی دیتابیس با خطا مواجه شد. داده‌های قبلی تغییر نکرده‌اند.")
    st.caption(f"جزئیات: {type(exc).__name__}: {exc}")
    st.stop()

prefs = shell.bootstrap_preferences()
theme.inject(prefs)
projects = db.query("SELECT id,name,domain,client,created FROM projects ORDER BY id DESC")
project_id = shell.resolve_project(prefs, projects)
page = shell.resolve_page(prefs)
range_key = shell.resolve_range()

shell.render_sidebar(prefs, page, project_id, projects)
shell.render_header(prefs, page, project_id, projects, range_key)
render_page(prefs, page, project_id, projects, range_key)

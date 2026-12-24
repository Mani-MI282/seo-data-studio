"""Shared page helpers."""
from __future__ import annotations

import streamlit as st

from ui.components import empty_state, page_header
from ui.icons import icon
from ui.navigation import build_url, visible_groups


def no_project_state(project_id: int | None, title: str, subtitle: str) -> bool:
    """Render a consistent onboarding state when no project exists."""
    if project_id is not None:
        return False
    page_header(title, subtitle)
    empty_state(
        "هنوز پروژه‌ای ساخته نشده است",
        "هر سایت یک پروژه مستقل با داده‌ها و تنظیمات جداگانه است. برای شروع، یک پروژه بسازید و سپس داده وارد کنید.",
        "folder-kanban",
        f'<a class="sds-btn sds-btn-primary" href="{build_url(page="projects")}" target="_self">{icon("plus", 15)} ساخت پروژه</a>',
    )
    return True


def current_project(project_id: int | None, projects: list[dict]) -> dict | None:
    return next((project for project in projects if project["id"] == project_id), None)


def hidden_pages(prefs: dict) -> list[str]:
    return list(prefs.get("hidden_pages") or [])


def visible_page_options(prefs: dict) -> list[tuple[str, str]]:
    options = []
    for group in visible_groups(hidden_pages(prefs)):
        for item in group["items"]:
            options.append((item["key"], item["label"]))
    return options

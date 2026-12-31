"""Navigation — 4 workspaces + tools (professional product shell)."""

from __future__ import annotations

WORKSPACES = [
    {
        "id": "home",
        "label": "نمای کلی",
        "icon": "◆",
        "items": [
            {"id": "dashboard", "label": "خانه عملیاتی", "icon": "◆"},
        ],
    },
    {
        "id": "data",
        "label": "داده و خزش",
        "icon": "◈",
        "items": [
            {"id": "crawler", "label": "خزشگر", "icon": "◈"},
            {"id": "ingest", "label": "ورود داده", "icon": "↓"},
            {"id": "projects", "label": "پروژه‌ها", "icon": "▣"},
        ],
    },
    {
        "id": "work",
        "label": "اقدام و تحلیل",
        "icon": "▣",
        "items": [
            {"id": "tasks", "label": "وظایف", "icon": "✓"},
            {"id": "analyze", "label": "تحلیل", "icon": "◈"},
            {"id": "compare", "label": "مقایسه", "icon": "⇄"},
            {"id": "url_dossier", "label": "پرونده URL", "icon": "☰"},
            {"id": "rules", "label": "قوانین", "icon": "⚙"},
        ],
    },
    {
        "id": "deliver",
        "label": "تحویل",
        "icon": "▤",
        "items": [
            {"id": "reports", "label": "گزارش و RAG", "icon": "▤"},
            {"id": "briefs", "label": "بریف", "icon": "✎"},
            {"id": "experiments", "label": "آزمایش", "icon": "◎"},
            {"id": "knowledge", "label": "دانش", "icon": "◉"},
            {"id": "simulator", "label": "شبیه‌ساز", "icon": "↗"},
            {"id": "settings", "label": "تنظیمات", "icon": "⚙"},
        ],
    },
]

NAV_GROUPS = WORKSPACES

ALL_NAV_IDS = [item["id"] for g in WORKSPACES for item in g["items"]]

LEGACY_MAP = {
    "داشبورد": "dashboard",
    "ورود داده": "ingest",
    "تحلیل داده": "analyze",
    "مقایسه Snapshot": "compare",
    "موتور قوانین": "rules",
    "پرونده URL": "url_dossier",
    "تسک‌ها": "tasks",
    "بریف محتوا": "briefs",
    "آزمایش‌ها": "experiments",
    "بانک دانش": "knowledge",
    "شبیه‌ساز": "simulator",
    "گزارش و پشتیبان": "reports",
}


def resolve_nav(selected_label: str) -> str:
    if selected_label in ALL_NAV_IDS:
        return selected_label
    return LEGACY_MAP.get(selected_label, "dashboard")


def label_for(nav_id: str) -> str:
    for g in WORKSPACES:
        for item in g["items"]:
            if item["id"] == nav_id:
                return item["label"]
    return nav_id


def workspace_for(nav_id: str) -> str:
    for g in WORKSPACES:
        for item in g["items"]:
            if item["id"] == nav_id:
                return g["id"]
    return "home"

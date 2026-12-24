"""Navigation model and URL helpers."""
from __future__ import annotations

from urllib.parse import urlencode

DEFAULT_PAGE = "dashboard"
SETTINGS_PAGE = "settings"

NAV_GROUPS = [
    {
        "title": "فضای کاری",
        "items": [
            {"key": "dashboard", "label": "داشبورد اصلی", "icon": "layout-dashboard", "help": "نمای کلی وضعیت پروژه و آخرین تحلیل‌ها"},
            {"key": "projects", "label": "مدیریت پروژه‌ها", "icon": "folder-kanban", "help": "ساخت و انتخاب پروژه‌های مستقل"},
            {"key": "ingest", "label": "مرکز ورود داده", "icon": "upload-cloud", "help": "ورود فایل‌های CSV، Excel، JSON و خروجی ابزارها"},
            {"key": "crawler", "label": "خزشگر سایت", "icon": "globe", "help": "تنظیمات خزش مسئولانه سایت (فعال‌سازی در فاز ۴)"},
        ],
    },
    {
        "title": "ابزارهای تحلیل",
        "items": [
            {"key": "analysis", "label": "تحلیل داده", "icon": "chart-no-axes-combined", "help": "تحلیل فنی، محتوا، لینک‌ها و بک‌لینک بر اساس داده واردشده"},
            {"key": "url_profile", "label": "پرونده URLها", "icon": "file-text", "help": "مشاهده همه شواهد مرتبط با یک URL"},
            {"key": "compare", "label": "مقایسه دوره‌ای", "icon": "git-compare-arrows", "help": "مقایسه دو Snapshot هم‌نوع"},
            {"key": "simulator", "label": "شبیه‌ساز رشد", "icon": "calculator", "help": "برآورد اثر بهبود CTR بر کلیک و تبدیل"},
        ],
    },
    {
        "title": "مدیریت عملیات",
        "items": [
            {"key": "rules", "label": "موتور قوانین", "icon": "scale", "help": "تعریف قوانین تک‌شرطی و اجرای آن‌ها روی داده"},
            {"key": "tasks", "label": "وظایف سئو", "icon": "list-checks", "help": "ثبت و پیگیری وظایف تیم"},
            {"key": "reports", "label": "گزارش‌ساز", "icon": "file-bar-chart", "help": "خروجی Excel، Word و CSV از تحلیل‌ها"},
            {"key": "backup", "label": "بکاپ و بازیابی", "icon": "database", "help": "پشتیبان‌گیری از دیتابیس و مشاهده نسخه‌ها"},
            {"key": "history", "label": "تاریخچه پردازش", "icon": "history", "help": "تاریخچه داده‌ها، Snapshotها و فعالیت‌ها"},
            {"key": "settings", "label": "تنظیمات", "icon": "settings-2", "help": "ظاهر، زبان رابط، منو و صفحه پیش‌فرض"},
        ],
    },
    {
        "title": "محتوای تیم",
        "items": [
            {"key": "brief", "label": "بریف محتوا", "icon": "notebook-pen", "help": "ثبت بریف محتوایی برای صفحات"},
            {"key": "experiments", "label": "آزمایش‌ها", "icon": "flask-conical", "help": "ثبت فرضیه و نتیجه آزمایش‌های سئو"},
            {"key": "knowledge", "label": "بانک دانش", "icon": "library", "help": "ثبت راه‌حل‌ها و آموخته‌های تیم"},
        ],
    },
]

PAGES: dict[str, dict] = {}
for _group in NAV_GROUPS:
    for _item in _group["items"]:
        PAGES[_item["key"]] = {**_item, "group": _group["title"]}

PAGE_LABELS = {key: item["label"] for key, item in PAGES.items()}
PAGE_ICONS = {key: item["icon"] for key, item in PAGES.items()}


def visible_groups(hidden_pages: list[str] | None) -> list[dict]:
    hidden = set(hidden_pages or [])
    result = []
    for group in NAV_GROUPS:
        items = [item for item in group["items"] if item["key"] not in hidden]
        if items:
            result.append({**group, "items": items})
    return result


def build_url(page: str | None = None, project_id: int | None = None, sidebar: bool | None = None, **params) -> str:
    query: dict[str, str] = {}
    if page:
        query["page"] = page
    if project_id is not None:
        query["project"] = str(project_id)
    if sidebar is not None:
        query["sidebar"] = "1" if sidebar else "0"
    for key, value in params.items():
        if value is None or value == "":
            continue
        query[key] = str(value)
    return "?" + urlencode(query) if query else "?"


def nav_url(page: str, project_id: int | None, sidebar_collapsed: bool, **params) -> str:
    return build_url(page=page, project_id=project_id, sidebar=sidebar_collapsed, **params)


def url_profile_url(project_id: int, url: str) -> str:
    return build_url(page="url_profile", project_id=project_id, url=url)


def next_theme(theme: str) -> str:
    order = ["light", "dark", "system"]
    return order[(order.index(theme) + 1) % len(order)] if theme in order else "light"

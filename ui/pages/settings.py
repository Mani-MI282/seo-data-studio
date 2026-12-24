"""Application settings (appearance and navigation preferences, persisted)."""
from __future__ import annotations

import streamlit as st

import db
from ui.components import callout, help_box, page_header
from ui.icons import icon
from ui.navigation import PAGES, PAGE_LABELS
from ui.theme import ACCENTS, DEFAULT_ACCENT, FONT_SIZES, THEME_LABELS

FONT_LABELS = {"small": "کوچک", "medium": "متوسط", "large": "بزرگ"}
SETTING_KEYS = [
    "set_theme",
    "set_accent",
    "set_font_size",
    "set_compact",
    "set_sidebar",
    "set_default_page",
    "set_default_project",
    "set_hidden",
]


def _reset_settings() -> None:
    for key in SETTING_KEYS:
        st.session_state.pop(key, None)
    db.save_preferences(dict(db.DEFAULT_PREFERENCES))


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "تنظیمات",
        "ظاهر، اندازه فونت، منوی کناری، منوهای مخفی و صفحه پیش‌فرض را برای این نصب تنظیم کنید. تنظیمات در دیتابیس ذخیره می‌شود.",
    )
    theme = prefs.get("theme", "system")
    if theme not in THEME_LABELS:
        theme = "system"
    accent = prefs.get("accent", DEFAULT_ACCENT)
    if accent not in ACCENTS:
        accent = DEFAULT_ACCENT
    font_size = prefs.get("font_size", "medium")
    if font_size not in FONT_SIZES:
        font_size = "medium"
    page_keys = list(PAGES.keys())
    default_page = prefs.get("default_page", "dashboard")
    if default_page not in PAGES:
        default_page = "dashboard"
    project_ids = [project["id"] for project in projects]
    default_project = prefs.get("default_project")
    if default_project not in project_ids:
        default_project = None
    hidden_pages = [key for key in (prefs.get("hidden_pages") or []) if key in PAGES and key != "settings"]

    with st.form("settings_form"):
        st.markdown(f'<div class="sds-card-title">{icon("sun", 17)} ظاهر برنامه</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            new_theme = st.radio(
                "تم",
                options=list(THEME_LABELS.keys()),
                index=list(THEME_LABELS.keys()).index(theme),
                format_func=lambda key: THEME_LABELS[key],
                horizontal=True,
                key="set_theme",
            )
        with col2:
            accent_options = list(ACCENTS.keys())
            new_accent = st.selectbox(
                "رنگ اصلی",
                options=accent_options,
                index=accent_options.index(accent),
                format_func=lambda key: f"{ACCENTS[key]['label']} ({key})",
                key="set_accent",
            )
        col3, col4 = st.columns(2)
        with col3:
            new_font_size = st.selectbox(
                "اندازه فونت",
                options=list(FONT_SIZES.keys()),
                index=list(FONT_SIZES.keys()).index(font_size),
                format_func=lambda key: FONT_LABELS.get(key, key),
                key="set_font_size",
            )
        with col4:
            new_compact = st.checkbox(
                "حالت فشرده جدول‌ها",
                value=bool(prefs.get("compact_tables")),
                key="set_compact",
            )

        st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sds-card-title">{icon("layout-dashboard", 17)} ناوبری و منو</div>', unsafe_allow_html=True)
        new_sidebar = st.checkbox(
            "منوی کناری به‌صورت جمع‌شده (فقط آیکون‌ها) شروع شود",
            value=bool(prefs.get("sidebar_collapsed")),
            key="set_sidebar",
        )
        nav_col1, nav_col2 = st.columns(2)
        with nav_col1:
            new_default_page = st.selectbox(
                "صفحه پیش‌فرض",
                options=page_keys,
                index=page_keys.index(default_page),
                format_func=lambda key: PAGE_LABELS.get(key, key),
                key="set_default_page",
            )
        with nav_col2:
            project_options = [None] + project_ids
            new_default_project = st.selectbox(
                "پروژه پیش‌فرض",
                options=project_options,
                index=project_options.index(default_project) if default_project in project_options else 0,
                format_func=lambda pid: "بدون پروژه پیش‌فرض"
                if pid is None
                else next((project["name"] for project in projects if project["id"] == pid), str(pid)),
                key="set_default_project",
            )
        hidden_options = [key for key in page_keys if key != "settings"]
        new_hidden = st.multiselect(
            "منوهای مخفی در نوار کناری",
            options=hidden_options,
            default=[key for key in hidden_pages if key in hidden_options],
            format_func=lambda key: PAGE_LABELS.get(key, key),
            key="set_hidden",
            help="صفحه تنظیمات همیشه از طریق آیکون چرخ‌دنده در هدر در دسترس است.",
        )

        submitted = st.form_submit_button("ذخیره تنظیمات", type="primary")
        if submitted:
            hidden_clean = [key for key in new_hidden if key != new_default_page]
            if new_default_page in new_hidden:
                st.info("صفحه پیش‌فرض از فهرست منوهای مخفی حذف شد تا هنگام شروع برنامه قابل دسترسی باشد.")
            updated = db.save_preferences(
                {
                    "theme": new_theme,
                    "accent": new_accent,
                    "font_size": new_font_size,
                    "compact_tables": bool(new_compact),
                    "sidebar_collapsed": bool(new_sidebar),
                    "default_page": new_default_page,
                    "default_project": new_default_project,
                    "hidden_pages": hidden_clean,
                }
            )
            st.session_state["sds_compact_tables"] = bool(updated.get("compact_tables"))
            st.success("تنظیمات ذخیره شد.")
            st.rerun()

    st.button("بازگردانی تنظیمات پیش‌فرض", key="settings_reset", on_click=_reset_settings)
    callout(
        "تنظیمات ظاهری و ناوبری برای همین نصب ذخیره می‌شود و بعد از Refresh و Restart کانتینر باقی می‌ماند. "
        "تغییر تم از دکمه هدر هم به‌صورت چرخه‌ای (روشن، تاریک، همگام با سیستم) ذخیره می‌شود.",
        "info",
        "settings-2",
    )
    help_box(
        [
            ("این بخش چه می‌کند؟", "تم روشن/تاریک/سیستم، رنگ اصلی، اندازه فونت، حالت فشرده جدول‌ها، وضعیت منوی کناری، صفحه و پروژه پیش‌فرض و منوهای مخفی را ذخیره می‌کند."),
            ("چه داده‌ای نیاز دارد؟", "همین فرم؛ نیازی به داده پروژه نیست."),
            ("نتیجه چه معنایی دارد؟", "تغییرات بلافاصله پس از ذخیره روی کل رابط اعمال می‌شوند و در جدول app_settings دیتابیس می‌مانند."),
            ("محدودیت‌ها", "تاریخ شمسی/میلادی، قالب نمایش اعداد، مسیر خروجی، آستانه قوانین، وزن امتیازدهی و تنظیمات پیشرفته خزش در فازهای ۸ تا ۱۰ اضافه می‌شوند."),
            ("بازگردانی", "دکمه بازگردانی، همه تنظیمات را به مقدار پیش‌فرض برمی‌گرداند و داده پروژه‌ها را تغییر نمی‌دهد."),
        ]
    )

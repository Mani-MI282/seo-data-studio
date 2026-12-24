"""Crawler configuration shell. Crawling itself is implemented in phase 4."""
from __future__ import annotations

import streamlit as st

import db
from ui.components import badge, callout, help_box, page_header
from ui.icons import icon
from ui.pages.common import no_project_state

DEFAULT_CRAWLER_SETTINGS = {
    "start_url": "",
    "discovery": "combined",
    "max_urls": 1000,
    "max_depth": 5,
    "rate": 1.0,
    "concurrency": 2,
    "include_patterns": "",
    "exclude_patterns": "",
    "mode": "html",
    "extract_fields": ["Title و Meta", "H1 تا H6", "لینک‌های داخلی", "Canonical", "Status Code"],
    "check_external_links": False,
    "save_html": False,
    "resume": True,
    "max_duration": 30,
}
DISCOVERY_OPTIONS = {
    "sitemap": "Sitemap",
    "internal_links": "لینک‌های داخلی",
    "url_list": "فهرست URL",
    "combined": "Sitemap + لینک داخلی",
}
MODE_OPTIONS = {"html": "HTML سریع", "js": "رندر JavaScript (فاز ۱۱)"}
EXTRACT_OPTIONS = [
    "Title و Meta",
    "H1 تا H6",
    "لینک‌های داخلی",
    "لینک‌های خارجی",
    "تصاویر و Alt",
    "Schema (JSON-LD)",
    "Canonical",
    "Hreflang",
    "Pagination",
    "Status Code",
    "وضعیت robots.txt",
    "حضور در Sitemap",
    "اطلاعات فروشگاهی",
]


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "خزشگر سایت",
        "تنظیمات خزش مسئولانه سایت را برای پروژه فعال ذخیره کنید. موتور خزش در فاز ۴ فعال می‌شود.",
        meta_html=badge("فعال‌سازی موتور خزش: فاز ۴", "warning", "clock"),
    )
    if no_project_state(project_id, "خزشگر سایت", ""):
        return

    callout(
        "این صفحه در فاز ۱ ساختار تنظیمات خزش را آماده و در دیتابیس ذخیره می‌کند؛ خزش واقعی، Sitemap، کنترل سرعت، "
        "ذخیره پیشرفت و خزش افزایشی در فازهای ۴، ۵ و ۱۱ پیاده‌سازی می‌شوند. هیچ درخواست شبکه‌ای در این نسخه ارسال نمی‌شود.",
        "info",
        "globe",
    )
    saved = db.get_project_setting(project_id, "crawler_settings", {}) or {}
    settings = {**DEFAULT_CRAWLER_SETTINGS, **saved}

    with st.form("crawler_settings_form"):
        st.markdown(f'<div class="sds-card-title">{icon("globe", 17)} تنظیمات شروع خزش</div>', unsafe_allow_html=True)
        col1, col2 = st.columns([2, 1])
        with col1:
            start_url = st.text_input("آدرس شروع", value=str(settings.get("start_url") or ""), placeholder="https://example.com")
        with col2:
            discovery_options = list(DISCOVERY_OPTIONS.keys())
            discovery = st.selectbox(
                "روش کشف صفحات",
                options=discovery_options,
                index=discovery_options.index(settings.get("discovery")) if settings.get("discovery") in discovery_options else 3,
                format_func=lambda key: DISCOVERY_OPTIONS[key],
            )
        col3, col4, col5, col6 = st.columns(4)
        with col3:
            max_urls = st.number_input("حداکثر صفحات", min_value=1, max_value=100000, value=int(settings.get("max_urls") or 1000))
        with col4:
            max_depth = st.number_input("عمق خزش", min_value=0, max_value=20, value=int(settings.get("max_depth") or 5))
        with col5:
            rate = st.number_input("سرعت درخواست (درخواست بر ثانیه)", min_value=0.1, max_value=10.0, value=float(settings.get("rate") or 1.0), step=0.1)
        with col6:
            concurrency = st.number_input("هم‌زمانی", min_value=1, max_value=10, value=int(settings.get("concurrency") or 2))
        col7, col8 = st.columns(2)
        with col7:
            include_patterns = st.text_area("مسیرهای مجاز (هر الگو در یک خط)", value=str(settings.get("include_patterns") or ""), placeholder="/product/\n/category/")
        with col8:
            exclude_patterns = st.text_area("مسیرهای مستثنا (هر الگو در یک خط)", value=str(settings.get("exclude_patterns") or ""), placeholder="/cart/\n/search/")
        col9, col10 = st.columns(2)
        with col9:
            mode_options = list(MODE_OPTIONS.keys())
            mode = st.selectbox(
                "نوع خزش",
                options=mode_options,
                index=mode_options.index(settings.get("mode")) if settings.get("mode") in mode_options else 0,
                format_func=lambda key: MODE_OPTIONS[key],
            )
        with col10:
            max_duration = st.number_input("محدودیت زمان (دقیقه)", min_value=1, max_value=1440, value=int(settings.get("max_duration") or 30))
        selected_fields = st.multiselect(
            "فیلدهای استخراج",
            options=EXTRACT_OPTIONS,
            default=[field for field in settings.get("extract_fields", []) if field in EXTRACT_OPTIONS],
        )
        col11, col12, col13 = st.columns(3)
        with col11:
            check_external = st.checkbox("بررسی لینک خارجی", value=bool(settings.get("check_external_links")))
        with col12:
            save_html = st.checkbox("ذخیره HTML", value=bool(settings.get("save_html")))
        with col13:
            resume = st.checkbox("ادامه خزش قبلی از نقطه ذخیره‌شده", value=bool(settings.get("resume", True)))

        submitted = st.form_submit_button("ذخیره تنظیمات خزش", type="primary")
        if submitted:
            payload = {
                "start_url": start_url.strip(),
                "discovery": discovery,
                "max_urls": int(max_urls),
                "max_depth": int(max_depth),
                "rate": float(rate),
                "concurrency": int(concurrency),
                "include_patterns": include_patterns.strip(),
                "exclude_patterns": exclude_patterns.strip(),
                "mode": mode,
                "extract_fields": selected_fields,
                "check_external_links": bool(check_external),
                "save_html": bool(save_html),
                "resume": bool(resume),
                "max_duration": int(max_duration),
            }
            db.set_project_setting(project_id, "crawler_settings", payload)
            st.success("تنظیمات خزش برای این پروژه ذخیره شد. در فاز ۴ همین تنظیمات مبنای اجرای خزش خواهد بود.")

    st.button("شروع خزش — فعال‌سازی در فاز ۴", disabled=True, key="crawler_start_disabled")
    callout(
        "خزش مسئولانه: رعایت robots.txt، شناسایی شفاف با User-Agent، محدودیت نرخ مستقل برای هر دامنه، رعایت Retry-After، "
        "توقف در برابر 403 مکرر یا CAPTCHA و عدم استفاده از چرخش IP. خزش فقط روی سایت‌هایی انجام می‌شود که اجازه بررسی آن‌ها را دارید.",
        "warning",
        "shield-check",
    )
    help_box(
        [
            ("این صفحه چه می‌کند؟", "تنظیمات خزش هر پروژه را ذخیره می‌کند تا موتور خزش فاز ۴ از همان مقادیر استفاده کند."),
            ("چه داده‌ای نیاز دارد؟", "آدرس شروع و سیاست‌های خزش؛ هیچ داده‌ای در این نسخه خزش نمی‌شود."),
            ("گزینه‌ها", "کشف صفحات (Sitemap، لینک داخلی، فهرست URL یا ترکیبی)، حداکثر صفحات، عمق، نرخ درخواست، هم‌زمانی، الگوهای مجاز/مستثنا، نوع خزش، فیلدهای استخراج و محدودیت زمان."),
            ("محدودیت‌ها", "موتور خزش، خزش آزمایشی، استخراج‌گر اختصاصی، کنترل زنده، ذخیره پیشرفت و رندر JavaScript در فازهای ۴، ۵ و ۱۱ اضافه می‌شوند. در این نسخه هیچ دکمه یا داده ساختگی برای خزش وجود ندارد."),
            ("نکته حقوقی", "پیش از خزش، اجازه بررسی سایت را داشته باشید و در صورت نیاز IP خزنده را به مدیر سرور معرفی کنید."),
        ]
    )

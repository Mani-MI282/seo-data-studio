"""Data import center: multi-file upload, preview, mapping and snapshot storage."""
from __future__ import annotations

import io

import pandas as pd
import streamlit as st

import db
import ingest as ingest_lib
from ui.components import (
    badge,
    callout,
    empty_state,
    esc,
    help_box,
    page_header,
    render_table,
    steps_html,
)
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import no_project_state

KIND_OPTIONS = ["gsc", "ga4", "crawl", "broken", "backlinks", "links", "other"]
KIND_LABELS = {
    "gsc": "Google Search Console",
    "ga4": "Google Analytics 4",
    "crawl": "خروجی خزش سایت (Screaming Frog / Sitebulb / خزشگر داخلی)",
    "broken": "لینک‌های شکسته",
    "backlinks": "بک‌لینک (Semrush / Ahrefs / سایر)",
    "links": "لینک‌های داخلی",
    "other": "سایر / سفارشی",
}
FIELD_LABELS = {
    "url": "URL / صفحه",
    "query": "کلمه کلیدی / کوئری",
    "clicks": "کلیک",
    "impressions": "ایمپرشن",
    "ctr": "CTR",
    "position": "رتبه",
    "country": "کشور",
    "device": "دستگاه",
    "date": "تاریخ",
    "status": "کد وضعیت HTTP",
    "broken": "لینک خراب / مقصد",
    "source": "صفحه مبدأ / محل قرارگیری",
    "anchor": "انکرتکست",
    "domain": "دامنه ارجاع‌دهنده",
    "target": "URL مقصد",
    "sessions": "نشست",
    "engaged": "نشست تعاملی",
    "events": "رویداد / تبدیل",
    "revenue": "درآمد",
    "title": "عنوان صفحه",
    "meta": "توضیحات متا",
    "h1": "H1",
    "canonical": "Canonical",
    "indexability": "وضعیت ایندکس",
    "depth": "عمق خزش",
    "inlinks": "لینک‌های ورودی",
    "outlinks": "لینک‌های خروجی",
    "redirect": "URL ریدایرکت",
    "words": "تعداد کلمات",
    "alt": "متن جایگزین تصویر",
    "rank": "رتبه کلمه",
    "competitor": "رقیب",
}


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "مرکز ورود داده",
        "فایل‌های ابزارهای سئو را وارد کنید؛ برنامه ساختار را تشخیص می‌دهد، نگاشت ستون‌ها را در اختیار شما می‌گذارد و داده را در پروژه فعال ذخیره می‌کند.",
    )
    if no_project_state(project_id, "مرکز ورود داده", ""):
        return

    st.markdown(
        steps_html(
            [
                ("انتخاب فایل", "کشیدن و رها کردن چند فایل هم‌زمان"),
                ("تشخیص منبع", "شناسایی نوع گزارش و ساختار ستون‌ها"),
                ("پیش‌نمایش", "نمایش نمونه ردیف‌ها و ستون‌ها"),
                ("تطبیق ستون‌ها", "اصلاح دستی نگاشت در صورت نیاز"),
                ("اعتبارسنجی", "بررسی ردیف‌های خالی و ناقص"),
                ("ثبت و تحلیل", "ذخیره Snapshot و آماده‌سازی تحلیل"),
            ]
        ),
        unsafe_allow_html=True,
    )
    callout(
        "ورود فایل‌های Search Console و Analytics به‌صورت فایل انجام می‌شود و برای هسته تحلیل نیازی به اتصال API نیست. "
        "داده‌ها فقط در دیتابیس محلی همین پروژه ذخیره می‌شوند.",
        "info",
        "shield-check",
    )

    kind = st.selectbox(
        "نوع داده",
        options=KIND_OPTIONS,
        format_func=lambda key: KIND_LABELS.get(key, key),
        key="sds_ingest_kind",
    )
    files = st.file_uploader(
        "فایل‌ها",
        type=["csv", "tsv", "xlsx", "xls", "txt", "json"],
        accept_multiple_files=True,
        key="sds_ingest_files",
        help="پشتیبانی از CSV، TSV، Excel، TXT (فهرست URL) و JSON. تشخیص Encoding و جداکننده به‌صورت خودکار انجام می‌شود.",
    )

    if not files:
        empty_state(
            "فایلی انتخاب نشده است",
            "فایل‌های خروجی Screaming Frog، Sitebulb، Semrush، Ahrefs، Search Console یا Analytics را اینجا رها کنید. "
            "می‌توانید چند فایل را هم‌زمان انتخاب کنید.",
            "upload-cloud",
        )
        help_box(
            [
                ("این ابزار چه می‌کند؟", "فایل را می‌خواند، Encoding و جداکننده را تشخیص می‌دهد، ستون‌ها را حدس می‌زند و پس از تأیید شما Snapshot ذخیره می‌کند."),
                ("چه داده‌ای نیاز دارد؟", "فایل CSV، TSV، Excel، JSON یا TXT. برای هر نوع داده، ستون‌های کلیدی متفاوت‌اند؛ نگاشت پیشنهادی را بررسی و در صورت نیاز اصلاح کنید."),
                ("ستون‌های ضروری", "برای Search Console: url و query/clicks/impressions/position. برای لینک شکسته: broken link و page where found. برای خزش: url و status."),
                ("محدودیت‌ها", "تشخیص خودکار منبع، Hash تکراری، ذخیره الگوی نگاشت و تاریخ دوره در فاز ۲ اضافه می‌شوند. فایل اصلی ذخیره نمی‌شود و فقط داده نگاشت‌شده در دیتابیس می‌ماند."),
                ("خطاهای رایج", "فایل قفل‌شده Excel، Encoding ناشناخته یا انتخاب Sheet اشتباه. پیام خطا زیر همان فایل نمایش داده می‌شود."),
            ]
        )
        return

    for index, uploaded in enumerate(files):
        with st.expander(f"{uploaded.name} — {uploaded.size / 1024:.1f} KB", expanded=True):
            try:
                sheet = 0
                if uploaded.name.lower().endswith((".xlsx", ".xls")):
                    sheets = pd.ExcelFile(io.BytesIO(uploaded.getvalue())).sheet_names
                    sheet = st.selectbox(
                        "Sheet",
                        sheets,
                        key=f"sds_ingest_sheet_{index}_{uploaded.name}",
                    )
                raw = ingest_lib.read_file(uploaded, sheet)
                raw.columns = [str(column) for column in raw.columns]
                st.markdown(
                    f'<div class="sds-table-toolbar"><span class="sds-table-meta">پیش‌نمایش {esc(uploaded.name)} — '
                    f'{len(raw)} ردیف، {len(raw.columns)} ستون</span>{badge("مرحله ۳: پیش‌نمایش", "info")}</div>',
                    unsafe_allow_html=True,
                )
                render_table(
                    raw.head(20),
                    key=f"ingest_raw_{index}",
                    project_id=None,
                    page_size=20,
                    compact=True,
                    searchable=False,
                )
                guess = ingest_lib.guess(raw.columns)
                options = [""] + list(raw.columns)
                mapping: dict[str, str] = {}
                with st.expander("نگاشت ستون‌ها", expanded=True):
                    st.caption("ستون‌های پیشنهادی را بررسی کنید. هر فیلدی که به آن نیاز ندارید می‌تواند خالی بماند.")
                    map_cols = st.columns(2)
                    for position, (field, candidate) in enumerate(guess.items()):
                        with map_cols[position % 2]:
                            mapping[field] = st.selectbox(
                                FIELD_LABELS.get(field, field),
                                options,
                                index=options.index(candidate) if candidate in options else 0,
                                key=f"sds_ingest_map_{index}_{field}",
                            )
                if st.checkbox("پاک‌سازی فاصله‌ها و یکسان‌سازی ی/ک فارسی", key=f"sds_ingest_clean_{index}"):
                    raw = ingest_lib.clean(raw)
                normalized = ingest_lib.normalize(raw, mapping)
                if not len(normalized.columns):
                    st.warning("حداقل یک ستون را نگاشت کنید.")
                    continue

                non_empty = normalized.astype(str).apply(lambda col: col.str.strip().ne("") & col.str.lower().ne("nan"))
                valid_rows = int(non_empty.any(axis=1).sum())
                invalid_rows = int(len(normalized) - valid_rows)
                st.markdown(
                    f'<div class="sds-page-meta">{badge(f"{len(normalized.columns)} ستون نگاشت‌شده", "info")}'
                    f'{badge(f"{valid_rows} ردیف معتبر", "success")}'
                    f'{badge(f"{invalid_rows} ردیف خالی", "warning" if invalid_rows else "neutral")}</div>',
                    unsafe_allow_html=True,
                )
                render_table(
                    normalized.head(10),
                    key=f"ingest_norm_{index}",
                    project_id=project_id,
                    page_size=10,
                    compact=True,
                    searchable=False,
                )
                if st.button("ذخیره Snapshot", key=f"sds_ingest_save_{index}", type="primary"):
                    snapshot_id = db.save_snapshot(project_id, uploaded.name, kind, normalized, uploaded.name)
                    st.success("داده با موفقیت ذخیره شد و برای تحلیل آماده است.")
                    href = build_url(page="analysis", project_id=project_id, snapshot=snapshot_id)
                    st.markdown(
                        f'<a class="sds-btn sds-btn-primary" href="{esc(href)}" target="_self">{icon("chart-no-axes-combined", 15)} مشاهده تحلیل این داده</a>',
                        unsafe_allow_html=True,
                    )
            except Exception as exc:
                st.error(f"خطا در خواندن فایل «{uploaded.name}»: {exc}")
                st.caption("نوع فایل، Encoding، انتخاب Sheet و جداکننده را بررسی کنید. داده‌ای برای این فایل ذخیره نشد.")

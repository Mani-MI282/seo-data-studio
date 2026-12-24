"""Project dashboard driven entirely by stored data."""
from __future__ import annotations

from html import escape

import streamlit as st

import db
from services import insights
from ui import charts
from ui.components import badge, empty_state, esc, help_box, page_header, section_head
from ui.icons import icon
from ui.navigation import build_url
from ui.pages.common import current_project

WIDGETS = [
    {"key": "summary", "label": "کارت‌های خلاصه", "icon": "layout-dashboard"},
    {"key": "health", "label": "سلامت سئو و پوشش داده", "icon": "shield-check"},
    {"key": "trend", "label": "روند موارد قابل بررسی", "icon": "trending-up"},
    {"key": "priority", "label": "اولویت اقدامات", "icon": "sliders-horizontal"},
    {"key": "recent", "label": "آخرین فعالیت‌ها", "icon": "history"},
    {"key": "snapshots", "label": "آخرین داده‌های ثبت‌شده", "icon": "database"},
]
WIDGET_LABELS = {item["key"]: item["label"] for item in WIDGETS}
WIDGET_KEYS = [item["key"] for item in WIDGETS]
DEFAULT_LAYOUT = list(WIDGET_KEYS)


def get_layout(project_id: int) -> list[str]:
    stored = db.get_project_setting(project_id, "dashboard_layout", None)
    if isinstance(stored, list):
        valid = []
        for key in stored:
            if key in WIDGET_LABELS and key not in valid:
                valid.append(key)
        if all(key in WIDGET_LABELS for key in stored):
            return valid
    return list(DEFAULT_LAYOUT)


def save_layout(project_id: int, layout: list[str]) -> None:
    db.set_project_setting(project_id, "dashboard_layout", layout)


def _render_customize(project_id: int, layout: list[str]) -> None:
    with st.popover("شخصی‌سازی داشبورد"):
        st.caption("ویجت‌های قابل نمایش و ترتیب آن‌ها برای همین پروژه ذخیره می‌شود.")
        visible = st.multiselect(
            "ویجت‌های قابل نمایش",
            options=WIDGET_KEYS,
            default=[key for key in layout if key in WIDGET_LABELS],
            format_func=lambda key: WIDGET_LABELS.get(key, key),
            key=f"dash_visible_{project_id}",
        )
        order = [key for key in layout if key in visible]
        order += [key for key in WIDGET_KEYS if key in visible and key not in order]
        st.markdown("**ترتیب نمایش**")
        if not order:
            st.caption("هیچ ویجتی انتخاب نشده است.")
        for index, key in enumerate(order):
            name_col, up_col, down_col = st.columns([5, 1, 1], vertical_alignment="center")
            name_col.markdown(
                f'<div style="font-size:12.5px;padding:4px 0">{esc(WIDGET_LABELS[key])}</div>',
                unsafe_allow_html=True,
            )
            if up_col.button("↑", key=f"dash_up_{project_id}_{key}", disabled=index == 0):
                new_order = list(order)
                new_order[index - 1], new_order[index] = new_order[index], new_order[index - 1]
                save_layout(project_id, new_order)
                st.session_state.pop(f"dash_visible_{project_id}", None)
                st.rerun()
            if down_col.button("↓", key=f"dash_down_{project_id}_{key}", disabled=index == len(order) - 1):
                new_order = list(order)
                new_order[index + 1], new_order[index] = new_order[index], new_order[index + 1]
                save_layout(project_id, new_order)
                st.session_state.pop(f"dash_visible_{project_id}", None)
                st.rerun()
        save_col, reset_col = st.columns(2)
        if save_col.button("ذخیره چیدمان", type="primary", key=f"dash_save_{project_id}"):
            save_layout(project_id, order)
            st.session_state.pop(f"dash_visible_{project_id}", None)
            st.rerun()
        if reset_col.button("بازگردانی پیش‌فرض", key=f"dash_reset_{project_id}"):
            save_layout(project_id, list(DEFAULT_LAYOUT))
            st.session_state.pop(f"dash_visible_{project_id}", None)
            st.rerun()


def _stat_card(label: str, value, sub: str, icon_name: str, href: str, tone: str = "") -> str:
    return (
        f'<a class="sds-stat-card" href="{esc(href)}" target="_self">'
        f'<div class="sds-stat-top"><span class="sds-stat-label">{esc(label)}</span>'
        f'<span class="sds-stat-icon {esc(tone)}">{icon(icon_name, 17)}</span></div>'
        f'<div class="sds-stat-value {esc(tone)}">{esc(value)}</div>'
        f'<div class="sds-stat-sub">{esc(sub)}</div></a>'
    )


def _render_summary(metrics: dict, project_id: int) -> str:
    latest = metrics.get("latest")
    latest_id = latest["id"] if latest else None
    ingest_href = build_url(page="ingest", project_id=project_id)
    issues_href = (
        build_url(page="analysis", project_id=project_id, snapshot=latest_id, filter="issues")
        if latest_id
        else ingest_href
    )
    high_href = (
        build_url(page="analysis", project_id=project_id, snapshot=latest_id, filter="issues", priority="high")
        if latest_id
        else ingest_href
    )
    broken_id = metrics.get("broken_snapshot_id")
    broken_href = (
        build_url(page="analysis", project_id=project_id, snapshot=broken_id, filter="issues")
        if broken_id
        else ingest_href
    )
    tasks_href = build_url(page="tasks", project_id=project_id, status="open")

    latest_name = latest.get("name") if latest else "—"
    latest_kind = insights.KIND_LABELS.get(latest.get("kind"), latest.get("kind") or "") if latest else ""
    issues_total = metrics.get("issues_total", 0)
    issues_high = metrics.get("issues_high", 0)
    broken_count = metrics.get("broken_count")
    broken_value = "—" if broken_count is None else broken_count
    broken_sub = "نیازمند بررسی" if broken_count else ("داده لینک شکسته وارد نشده" if broken_count is None else "لینک خرابی یافت نشد")

    cards = [
        _stat_card(
            "موارد قابل بررسی",
            issues_total,
            f"در آخرین داده: {latest_name}" if latest else "داده‌ای برای تحلیل موجود نیست",
            "alert-triangle",
            issues_href,
            "warning" if issues_total else "",
        ),
        _stat_card(
            "اولویت بالا",
            issues_high,
            f"از {issues_total} مورد قابل بررسی" if latest else "داده‌ای برای تحلیل موجود نیست",
            "shield-check",
            high_href,
            "danger" if issues_high else "",
        ),
        _stat_card(
            "لینک‌های خراب",
            broken_value,
            broken_sub,
            "link",
            broken_href,
            "warning" if broken_count else "",
        ),
        _stat_card(
            "وظایف باز",
            metrics.get("open_tasks", 0),
            f"از مجموع {metrics.get('tasks_total', 0)} وظیفه ثبت‌شده",
            "list-checks",
            tasks_href,
        ),
    ]
    return f'<div class="sds-stat-grid">{"".join(cards)}</div>'


def _render_health(metrics: dict) -> str:
    counts = metrics.get("kind_counts", {})
    max_count = max(counts.values(), default=0) or 1
    rows = []
    for kind, label in insights.KIND_LABELS.items():
        count = counts.get(kind, 0)
        width = (count / max_count * 100) if count else 0
        rows.append(
            f'<div class="sds-coverage-row"><span class="sds-coverage-name">{esc(label)}</span>'
            f'<span class="sds-coverage-track"><span class="sds-coverage-fill" style="display:block;width:{width:.1f}%"></span></span>'
            f'<span class="sds-coverage-value">{count}</span></div>'
        )
    gauge = (
        '<div class="sds-gauge">'
        '<svg viewBox="0 0 120 120" aria-hidden="true">'
        '<circle cx="60" cy="60" r="48" stroke="var(--sds-surface-tertiary)" stroke-width="10" fill="none"/>'
        '<circle cx="60" cy="60" r="48" stroke="var(--sds-primary)" stroke-width="10" fill="none" '
        'stroke-dasharray="0 301.6" stroke-linecap="round" transform="rotate(-90 60 60)"/>'
        "</svg>"
        '<div class="sds-gauge-center"><span class="sds-gauge-value">—</span>'
        '<span class="sds-gauge-label">از ۱۰۰</span></div></div>'
        '<div class="sds-gauge-note">قابل ارزیابی نیست</div>'
    )
    body = (
        f'<div class="sds-health"><div>{gauge}</div><div>{"".join(rows)}</div></div>'
        '<p class="sds-card-desc" style="margin-top:10px">امتیاز سلامت سئو در فاز ۸ پس از پیاده‌سازی موتور قوانین و '
        "وزن‌های قابل تنظیم فعال می‌شود. تا آن زمان هیچ امتیاز ساختگی نمایش داده نمی‌شود؛ این بخش فقط پوشش واقعی "
        "داده‌های ثبت‌شده در بازه انتخاب‌شده را نشان می‌دهد.</p>"
    )
    return body


def _render_trend(project_id: int, range_key: str) -> str:
    series = insights.trend_series(project_id, range_key)
    if not series:
        return (
            '<div class="sds-empty" style="padding:24px"><div class="sds-empty-title">داده کافی برای روند وجود ندارد</div>'
            '<div class="sds-empty-text">با ثبت Snapshotهای بیشتر، روند موارد قابل بررسی نمایش داده می‌شود.</div></div>'
        )
    body = charts.line_chart(series)
    body += (
        '<p class="sds-card-desc" style="margin-top:8px">هر نقطه، تعداد موارد قابل بررسی در خروجی تحلیل همان '
        "Snapshot است؛ این عدد از داده واقعی همان Snapshot محاسبه می‌شود.</p>"
    )
    return body


def _render_priority(metrics: dict, project_id: int) -> str:
    latest = metrics.get("latest")
    groups = insights.priority_groups(metrics.get("issues_df"), limit=6)
    if not groups or not latest:
        return (
            '<div class="sds-empty" style="padding:24px"><div class="sds-empty-title">موردی برای اولویت‌بندی یافت نشد</div>'
            '<div class="sds-empty-text">در آخرین Snapshot تحلیل‌شده، مورد قابل بررسی ثبت نشده است.</div></div>'
        )
    top = max(item["count"] for item in groups) or 1
    rows = []
    for item in groups:
        href = build_url(
            page="analysis",
            project_id=project_id,
            snapshot=latest["id"],
            filter="issues",
            issue=item["type"],
        )
        width = max(2.0, item["count"] / top * 100)
        rows.append(
            f'<a class="sds-priority-row" href="{esc(href)}" target="_self">'
            f'<div class="sds-priority-head"><span class="sds-priority-name">{icon("alert-triangle", 14)}'
            f"{esc(item['type'])} {badge(item['tone_label'], item['tone'])}</span>"
            f'<span class="sds-priority-count">{item["count"]}</span></div>'
            f'<div class="sds-bar-track"><div class="sds-bar-fill {esc(item["tone"])}" style="width:{width:.1f}%"></div></div></a>'
        )
    return "".join(rows)


def _render_recent(project_id: int, range_key: str) -> str:
    items = insights.recent_activity(project_id, range_key, limit=8)
    if not items:
        return (
            '<div class="sds-empty" style="padding:24px"><div class="sds-empty-title">فعالیتی ثبت نشده است</div>'
            '<div class="sds-empty-text">ورود داده، ساخت وظیفه یا ثبت یادداشت در این بخش نمایش داده می‌شود.</div></div>'
        )
    rows = []
    for item in items:
        href = build_url(page=item["page"], project_id=project_id, **item.get("params", {}))
        time_text = str(item.get("time") or "")[:16].replace("T", " ")
        rows.append(
            f'<a class="sds-activity-item" href="{esc(href)}" target="_self">'
            f'<span class="sds-activity-icon">{icon(item.get("icon", "activity"), 15)}</span>'
            f'<span><span class="sds-activity-title">{esc(item.get("title"))}</span>'
            f'<span class="sds-activity-meta">{esc(item.get("meta"))}</span></span>'
            f'<span class="sds-activity-time">{esc(time_text)}</span></a>'
        )
    return "".join(rows)


def _render_snapshots(metrics: dict, project_id: int) -> str:
    snaps = metrics.get("snapshots", [])[:5]
    if not snaps:
        return (
            '<div class="sds-empty" style="padding:24px"><div class="sds-empty-title">داده‌ای ثبت نشده است</div>'
            '<div class="sds-empty-text">فایل‌های خود را از مرکز ورود داده اضافه کنید.</div></div>'
        )
    rows = []
    for snapshot in snaps:
        href = build_url(page="analysis", project_id=project_id, snapshot=snapshot["id"])
        kind_label = insights.KIND_LABELS.get(snapshot.get("kind"), snapshot.get("kind") or "داده")
        date_text = str(snapshot.get("created") or "")[:16].replace("T", " ")
        rows.append(
            f'<tr><td>{esc(snapshot.get("name") or snapshot.get("filename") or "Snapshot")}</td>'
            f'<td>{badge(kind_label, "info")}</td>'
            f'<td><span class="sds-ltr">{snapshot.get("row_count", 0)}</span></td>'
            f'<td><span class="sds-ltr">{esc(date_text)}</span></td>'
            f'<td><a class="sds-url-link" href="{esc(href)}" target="_self">مشاهده تحلیل</a></td></tr>'
        )
    return (
        '<div class="sds-table-wrap" style="max-height:none"><table class="sds-table">'
        "<thead><tr><th>نام داده</th><th>نوع</th><th>ردیف</th><th>تاریخ ثبت</th><th></th></tr></thead>"
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def _widget_card(title: str, desc: str, icon_name: str, body: str) -> None:
    st.markdown(
        f'<div class="sds-card">{section_head(title, desc, icon_name)}{body}</div>',
        unsafe_allow_html=True,
    )


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header("داشبورد پروژه", "نمای کلی وضعیت سئو و آخرین تحلیل‌ها")
    if project_id is None:
        empty_state(
            "برای شروع یک پروژه بسازید",
            "هر سایت یک پروژه مستقل دارد. پس از ساخت پروژه، داده‌ها را وارد کنید تا داشبورد از داده واقعی پر شود.",
            "folder-kanban",
            f'<a class="sds-btn sds-btn-primary" href="{build_url(page="projects")}" target="_self">{icon("plus", 15)} مدیریت پروژه‌ها</a>',
        )
        return

    project = current_project(project_id, projects) or {"id": project_id, "name": "پروژه"}
    all_snapshots = db.snapshots(project_id)
    if not all_snapshots:
        page_header("داشبورد پروژه", "نمای کلی وضعیت سئو و آخرین تحلیل‌ها")
        empty_state(
            "هنوز داده‌ای برای این پروژه ثبت نشده است",
            "فایل‌های Search Console، Analytics، خروجی خزش، لینک‌های شکسته یا بک‌لینک را وارد کنید. "
            "داشبورد پس از ثبت داده، شاخص‌ها را از همان داده‌ها محاسبه می‌کند.",
            "upload-cloud",
            f'<a class="sds-btn sds-btn-primary" href="{build_url(page="ingest", project_id=project_id)}" target="_self">{icon("upload-cloud", 15)} ورود داده</a>'
            f'<a class="sds-btn" href="{build_url(page="crawler", project_id=project_id)}" target="_self">{icon("globe", 15)} تنظیمات خزشگر</a>',
        )
        help_box(
            [
                ("این داشبورد چه می‌کند؟", "شاخص‌های واقعی پروژه را از Snapshotهای ذخیره‌شده و رکوردهای تیم محاسبه و نمایش می‌دهد."),
                ("چه داده‌ای لازم است؟", "حداقل یک Snapshot واردشده از مرکز ورود داده. برای کارت وظایف، ثبت وظیفه در بخش وظایف سئو."),
                ("محدودیت فعلی", "امتیاز سلامت سئو و اولویت‌بندی پیشرفته در فاز ۸ فعال می‌شوند؛ تا آن زمان مقدار ساختگی نمایش داده نمی‌شود."),
            ]
        )
        return

    with st.spinner("در حال محاسبه شاخص‌های داشبورد..."):
        metrics = insights.dashboard_metrics(project_id, range_key)
    layout = get_layout(project_id)
    latest = metrics.get("latest")
    latest_text = latest.get("name") if latest else "بدون داده در این بازه"
    range_label = insights.RANGE_OPTIONS.get(range_key, range_key)
    meta_html = (
        badge(project.get("name") or "پروژه", "info", "folder")
        + (f'<span class="sds-badge sds-badge-neutral"><span class="sds-ltr">{esc(project.get("domain"))}</span></span>' if project.get("domain") else "")
        + badge(f"بازه: {range_label}", "neutral", "calendar")
        + badge(f"آخرین داده: {latest_text}", "neutral", "database")
        + badge(f"{metrics.get('snapshot_count', 0)} داده ثبت‌شده", "neutral", "layers")
    )
    meta_col, customize_col = st.columns([4.4, 1.6], vertical_alignment="center")
    with meta_col:
        st.markdown(f'<div class="sds-page-meta">{meta_html}</div>', unsafe_allow_html=True)
    with customize_col:
        _render_customize(project_id, layout)

    if metrics.get("snapshot_count", 0) == 0:
        empty_state(
            "در این بازه زمانی داده‌ای ثبت نشده است",
            "بازه زمانی دیگری را از هدر انتخاب کنید یا داده جدید وارد کنید.",
            "calendar",
            f'<a class="sds-btn sds-btn-primary" href="{build_url(page="dashboard", project_id=project_id, range="all")}" target="_self">نمایش همه زمان‌ها</a>',
        )
        return

    if not layout:
        empty_state(
            "همه ویجت‌های داشبورد مخفی شده‌اند",
            "از بخش «شخصی‌سازی داشبورد» ویجت‌های مورد نیاز را انتخاب کنید یا چیدمان پیش‌فرض را بازگردانید.",
            "layout-dashboard",
        )
        return

    for key in layout:
        if key == "summary":
            st.markdown(_render_summary(metrics, project_id), unsafe_allow_html=True)
        elif key == "health":
            _widget_card(
                "سلامت سئو و پوشش داده",
                "پوشش واقعی انواع داده ثبت‌شده در این بازه؛ امتیاز سلامت در فاز ۸ فعال می‌شود.",
                "shield-check",
                _render_health(metrics),
            )
        elif key == "trend":
            _widget_card(
                "روند موارد قابل بررسی",
                "تعداد موارد قابل بررسی در تحلیل Snapshotهای اخیر همین پروژه.",
                "trending-up",
                _render_trend(project_id, range_key),
            )
        elif key == "priority":
            _widget_card(
                "اولویت اقدامات",
                "دسته‌بندی موارد قابل بررسی در آخرین Snapshot؛ برای دیدن ردیف‌ها روی هر مورد کلیک کنید.",
                "sliders-horizontal",
                _render_priority(metrics, project_id),
            )
        elif key == "recent":
            _widget_card(
                "آخرین فعالیت‌ها",
                "آخرین داده‌ها، وظایف، قوانین و یادداشت‌های ثبت‌شده در این پروژه.",
                "history",
                _render_recent(project_id, range_key),
            )
        elif key == "snapshots":
            _widget_card(
                "آخرین داده‌های ثبت‌شده",
                "برای مشاهده تحلیل کامل هر داده روی «مشاهده تحلیل» کلیک کنید.",
                "database",
                _render_snapshots(metrics, project_id),
            )

    help_box(
        [
            ("این داشبورد چه می‌کند؟", "شاخص‌ها را از داده واقعی پروژه محاسبه می‌کند و هر کارت قابل کلیک است تا جدول فیلترشده همان شاخص باز شود."),
            ("چه داده‌ای لازم است؟", "Snapshotهای واردشده در مرکز ورود داده. برای نمودار روند، چند Snapshot لازم است."),
            ("نتیجه تحلیل چه معنایی دارد؟", "«موارد قابل بررسی» خروجی قوانین تحلیل فعلی روی آخرین Snapshot است؛ این عدد امتیاز سلامت سئو نیست."),
            ("محدودیت‌ها", "امتیاز سلامت، خزش زنده، صف پردازش پس‌زمینه و اولویت‌بندی پیشرفته در فازهای بعدی اضافه می‌شوند."),
            ("شخصی‌سازی", "چیدمان هر پروژه جداگانه ذخیره می‌شود و با «بازگردانی پیش‌فرض» قابل بازنشانی است."),
        ]
    )

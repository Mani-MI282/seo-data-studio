"""Reusable UI building blocks (HTML cards, tables, badges, empty states)."""
from __future__ import annotations

import math
from html import escape

import pandas as pd
import streamlit as st

from ui.icons import icon
from ui.navigation import url_profile_url

URL_COLUMNS = {
    "url",
    "page",
    "pages",
    "address",
    "landing page",
    "landing page + query string",
    "صفحه",
    "آدرس",
    "source",
    "target",
    "broken",
    "redirect",
    "canonical",
    "destination",
    "broken link",
    "page where found",
    "source url",
    "destination url",
    "redirect url",
    "redirect destination",
    "canonical link element",
    "location",
    "broken url",
}
STATUS_COLUMNS = {"status", "status code", "http status", "server response", "status_code"}
PRIORITY_COLUMNS = {"priority", "severity", "اولویت", "شدت"}
STATE_COLUMNS = {"state", "وضعیت"}


def esc(value) -> str:
    return escape(str(value), quote=True)


def badge(text: str, tone: str = "neutral", icon_name: str | None = None) -> str:
    ic = icon(icon_name, 12) if icon_name else ""
    return f'<span class="sds-badge sds-badge-{esc(tone)}">{ic}{esc(text)}</span>'


def page_header(title: str, subtitle: str = "", meta_html: str = "", actions_html: str = "") -> None:
    actions = f'<div class="sds-actions">{actions_html}</div>' if actions_html else ""
    meta = f'<div class="sds-page-meta">{meta_html}</div>' if meta_html else ""
    st.markdown(
        f"""
        <div class="sds-page-head">
          <div>
            <h1 class="sds-page-title">{esc(title)}</h1>
            <p class="sds-page-subtitle">{esc(subtitle)}</p>
            {meta}
          </div>
          {actions}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_head(title: str, desc: str = "", icon_name: str = "", actions_html: str = "") -> str:
    ic = f'<span class="sds-card-icon">{icon(icon_name, 18)}</span>' if icon_name else ""
    desc_html = f'<p class="sds-card-desc">{esc(desc)}</p>' if desc else ""
    actions = f'<div class="sds-actions">{actions_html}</div>' if actions_html else ""
    return (
        f'<div class="sds-card-head"><div><div class="sds-card-title">{ic}{esc(title)}</div>'
        f"{desc_html}</div>{actions}</div>"
    )


def card(title: str, body_html: str, desc: str = "", icon_name: str = "", actions_html: str = "") -> None:
    st.markdown(
        f'<div class="sds-card">{section_head(title, desc, icon_name, actions_html)}{body_html}</div>',
        unsafe_allow_html=True,
    )


def callout(text_html: str, tone: str = "info", icon_name: str | None = None) -> None:
    ic_name = icon_name or {"info": "info", "warning": "alert-triangle", "danger": "alert-triangle", "success": "check-circle"}.get(tone, "info")
    st.markdown(
        f'<div class="sds-callout {esc(tone)}">{icon(ic_name, 17)}<div>{text_html}</div></div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, text: str = "", icon_name: str = "database", actions_html: str = "") -> None:
    actions = f'<div class="sds-actions">{actions_html}</div>' if actions_html else ""
    st.markdown(
        f"""
        <div class="sds-empty">
          <div class="sds-empty-icon">{icon(icon_name, 24)}</div>
          <div class="sds-empty-title">{esc(title)}</div>
          <div class="sds-empty-text">{esc(text)}</div>
          {actions}
        </div>
        """,
        unsafe_allow_html=True,
    )


def help_box(sections: list[tuple[str, str]]) -> None:
    items = "".join(f"<li><strong>{esc(label)}:</strong> {esc(text)}</li>" for label, text in sections)
    st.markdown(
        f'<details class="sds-help"><summary>{icon("circle-help", 15)} راهنمای این بخش</summary>'
        f'<div class="sds-help-body"><ul>{items}</ul></div></details>',
        unsafe_allow_html=True,
    )


def steps_html(steps: list[tuple[str, str]]) -> str:
    cells = []
    for index, (title, desc) in enumerate(steps, 1):
        cells.append(
            f'<div class="sds-step"><div class="sds-step-num">{index}</div>'
            f'<div><div class="sds-step-title">{esc(title)}</div><div class="sds-step-desc">{esc(desc)}</div></div></div>'
        )
    return f'<div class="sds-steps">{"".join(cells)}</div>'


def _is_url_column(column) -> bool:
    name = str(column).strip().lower()
    return name in URL_COLUMNS or name.endswith(" url") or name.startswith("url ")


def _is_numeric_column(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def _badge_tone(column, value) -> str | None:
    name = str(column).strip().lower()
    text = str(value).strip()
    low = text.lower()
    if name in STATUS_COLUMNS:
        try:
            code = int(float(text))
        except ValueError:
            code = None
        if code is not None:
            if code >= 500:
                return "danger"
            if code >= 400:
                return "warning"
            if code >= 300:
                return "info"
            if code >= 200:
                return "success"
        if low in {"indexable", "true"}:
            return "success"
        if low in {"noindex", "false", "blocked"}:
            return "warning"
    if name in PRIORITY_COLUMNS:
        if low in {"بالا", "بحرانی", "high", "critical", "urgent"}:
            return "danger"
        if low in {"متوسط", "warning", "medium", "normal"}:
            return "warning"
        if low in {"پایین", "low", "info"}:
            return "info"
    if name in STATE_COLUMNS:
        if low in {"جدید", "new"}:
            return "info"
        if low in {"انجام‌شده", "تأییدشده", "done", "resolved"}:
            return "success"
        if low in {"مشترک", "unchanged"}:
            return "neutral"
        if "مشاهده نشد" in text or "حذف" in text:
            return "warning"
    if name == "indexability":
        if "indexable" in low and "non" not in low:
            return "success"
        if "non" in low or "noindex" in low:
            return "warning"
    return None


def _cell_html(column, value, project_id: int | None, is_numeric: bool) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)) or pd.isna(value):
        return '<span class="sds-cell-empty">—</span>'
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none", "nat"}:
        return '<span class="sds-cell-empty">—</span>'

    tone = _badge_tone(column, value)
    if tone:
        return badge(text, tone)

    if _is_url_column(column):
        if text.lower().startswith(("http://", "https://")) and project_id is not None:
            href = url_profile_url(project_id, text)
            return f'<a class="sds-url-link" href="{esc(href)}" target="_self" title="{esc(text)}">{esc(text)}</a>'
        return f'<span class="sds-url-link">{esc(text)}</span>'

    if is_numeric:
        if isinstance(value, float) and value.is_integer():
            text = str(int(value))
        return f'<span class="sds-ltr">{esc(text)}</span>'
    return esc(text)


def render_table(
    df: pd.DataFrame,
    key: str,
    project_id: int | None = None,
    page_size: int = 50,
    compact: bool = False,
    searchable: bool = True,
    empty_title: str = "داده‌ای برای نمایش وجود ندارد",
    empty_text: str = "پس از ورود داده یا اجرای تحلیل، ردیف‌ها در این جدول نمایش داده می‌شوند.",
) -> None:
    """Render a theme-aware RTL HTML table with search and pagination."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        empty_state(empty_title, empty_text, "table")
        return

    compact = bool(compact or st.session_state.get("sds_compact_tables", False))
    frame = df.copy()
    frame.columns = [str(c) for c in frame.columns]

    if searchable and len(frame) > 8:
        query = st.text_input(
            "جست‌وجو در جدول",
            key=f"tbl_search_{key}",
            placeholder="جست‌وجو در این جدول...",
            label_visibility="collapsed",
        ).strip()
        if query:
            mask = pd.Series(False, index=frame.index)
            for column in frame.columns:
                mask |= frame[column].astype(str).str.contains(query, case=False, na=False, regex=False)
            frame = frame[mask]

    total = len(frame)
    if total == 0:
        empty_state("نتیجه‌ای یافت نشد", "عبارت جست‌وجو را تغییر دهید یا آن را پاک کنید.", "search")
        return

    page_size = max(5, int(page_size))
    total_pages = max(1, math.ceil(total / page_size))
    page_key = f"tbl_page_{key}"
    try:
        page = int(st.session_state.get(page_key, 1))
    except (TypeError, ValueError):
        page = 1
    page = min(max(1, page), total_pages)
    st.session_state[page_key] = page

    start = (page - 1) * page_size
    end = min(start + page_size, total)
    view = frame.iloc[start:end]

    if total_pages > 1:
        with st.container(key=f"sds_pager_{key}"):
            info_col, prev_col, next_col = st.columns([4, 1, 1], vertical_alignment="center")
            info_col.markdown(
                f'<div class="sds-pager-info">نمایش {start + 1} تا {end} از {total} ردیف — صفحه {page} از {total_pages}</div>',
                unsafe_allow_html=True,
            )
            if prev_col.button("قبلی", key=f"tbl_prev_{key}", disabled=page <= 1):
                st.session_state[page_key] = page - 1
                st.rerun()
            if next_col.button("بعدی", key=f"tbl_next_{key}", disabled=page >= total_pages):
                st.session_state[page_key] = page + 1
                st.rerun()
    else:
        st.markdown(f'<div class="sds-table-meta">نمایش {total} ردیف</div>', unsafe_allow_html=True)

    headers = "".join(f"<th>{esc(column)}</th>" for column in view.columns)
    numeric_flags = {column: _is_numeric_column(frame[column]) for column in view.columns}
    rows = []
    for _, row in view.iterrows():
        cells = "".join(
            f"<td>{_cell_html(column, row[column], project_id, numeric_flags[column])}</td>"
            for column in view.columns
        )
        rows.append(f"<tr>{cells}</tr>")
    class_name = "sds-table compact" if compact else "sds-table"
    st.markdown(
        f'<div class="sds-table-wrap"><table class="{class_name}"><thead><tr>{headers}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def download_buttons(tables: dict[str, pd.DataFrame], key_prefix: str = "dl") -> None:
    """Excel / Word / CSV download row for a set of tables."""
    from export import excel, word

    if not tables:
        return
    first = next(iter(tables.values()))
    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button(
            "خروجی Excel",
            excel(tables),
            "seo-data-studio.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{key_prefix}_xlsx",
        )
    with col2:
        st.download_button(
            "خروجی Word",
            word(tables),
            "seo-data-studio.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"{key_prefix}_docx",
        )
    with col3:
        st.download_button(
            "خروجی CSV",
            first.to_csv(index=False).encode("utf-8-sig"),
            "seo-data-studio.csv",
            mime="text/csv",
            key=f"{key_prefix}_csv",
        )

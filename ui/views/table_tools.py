"""Search, multi-column filters, column choice, frozen URL column and export for result tables.

Logic lives in domain/table_view.py. This module only builds widgets. Saved views are stored
by the caller through `on_save` / `on_delete`, so this file never touches the database.
"""

from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from domain import table_view as tv

RULE_SLOTS = 3


def _init_state(key: str, columns: list[str], view_ids: list[int]) -> None:
    """Set defaults and drop stale values, so every widget value is one of its current options.
    Streamlit rejects a selectbox/multiselect value that is not among its options."""
    st.session_state.setdefault(f"{key}__search", "")
    selected = st.session_state.get(f"{key}__columns")
    st.session_state[f"{key}__columns"] = [c for c in (selected or columns) if c in columns] or list(columns)
    for i in range(RULE_SLOTS):
        st.session_state.setdefault(f"{key}__rcol_{i}", "")
        if st.session_state[f"{key}__rcol_{i}"] not in [""] + columns:
            st.session_state[f"{key}__rcol_{i}"] = ""
        st.session_state.setdefault(f"{key}__rop_{i}", "contains")
        if st.session_state[f"{key}__rop_{i}"] not in tv.OPERATORS:
            st.session_state[f"{key}__rop_{i}"] = "contains"
        st.session_state.setdefault(f"{key}__rval_{i}", "")
    if st.session_state.get(f"{key}__saved_pick") not in [None, *view_ids]:
        st.session_state[f"{key}__saved_pick"] = None


def _apply_selected(key: str, saved_views: list[dict], columns: list[str]) -> None:
    """on_click callback for 'اعمال'. Runs before widgets are rebuilt, so writing their state is allowed."""
    chosen = st.session_state.get(f"{key}__saved_pick")
    view = next((v for v in saved_views if v["id"] == chosen), None)
    if view is not None:
        _apply_view(key, view, columns)


def _apply_view(key: str, view: dict, columns: list[str]) -> None:
    """Callback: write a saved view into the widget state (must run before widgets are created)."""
    st.session_state[f"{key}__search"] = view.get("search", "")
    st.session_state[f"{key}__columns"] = [c for c in view.get("columns", []) if c in columns] or list(columns)
    rules = view.get("rules", [])
    for i in range(RULE_SLOTS):
        rule = rules[i] if i < len(rules) else {}
        st.session_state[f"{key}__rcol_{i}"] = rule.get("column", "") if rule.get("column") in columns else ""
        st.session_state[f"{key}__rop_{i}"] = rule.get("op", "contains")
        st.session_state[f"{key}__rval_{i}"] = rule.get("value", "")


def render_table_tools(
    df: pd.DataFrame,
    key: str,
    *,
    freeze_column: str = "url",
    saved_views: list[dict] | None = None,
    on_save: Callable[[str, dict], None] | None = None,
    on_delete: Callable[[int], None] | None = None,
    height: int = 380,
) -> pd.DataFrame:
    """Render the controls and the table. Returns the rows and columns the user currently sees."""
    columns = [str(c) for c in df.columns]
    _init_state(key, columns, [v["id"] for v in (saved_views or [])])

    with st.container(border=True):
        st.text_input(
            "جست‌وجو در همه ستون‌ها",
            key=f"{key}__search",
            placeholder="عبارت یا بخشی از URL…",
        )
        for i in range(RULE_SLOTS):
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                st.selectbox(
                    "ستون",
                    [""] + columns,
                    key=f"{key}__rcol_{i}",
                    format_func=lambda x: "— بدون فیلتر —" if x == "" else x,
                )
            with c2:
                st.selectbox(
                    "شرط",
                    list(tv.OPERATORS.keys()),
                    key=f"{key}__rop_{i}",
                    format_func=lambda x: tv.OPERATORS[x],
                )
            with c3:
                st.text_input("مقدار", key=f"{key}__rval_{i}")
        st.multiselect("ستون‌های نمایش", columns, key=f"{key}__columns")

        if saved_views is not None:
            names = {v["id"]: v["name"] for v in saved_views}
            s1, s2, s3 = st.columns([2, 1, 1])
            with s1:
                chosen = st.selectbox(
                    "فیلتر ذخیره‌شده",
                    [None] + [v["id"] for v in saved_views],
                    format_func=lambda x: "— انتخاب —" if x is None else names[x],
                    key=f"{key}__saved_pick",
                )
            with s2:
                st.write("")
                st.button(
                    "اعمال",
                    key=f"{key}__apply",
                    disabled=chosen is None,
                    use_container_width=True,
                    on_click=_apply_selected,
                    args=(key, saved_views or [], columns),
                )
            with s3:
                st.write("")
                if st.button("حذف", key=f"{key}__del", disabled=chosen is None, use_container_width=True) and on_delete:
                    on_delete(chosen)
                    st.rerun()
            if on_save is not None:
                n1, n2 = st.columns([3, 1])
                with n1:
                    view_name = st.text_input("نام فیلتر برای ذخیره", key=f"{key}__save_name")
                with n2:
                    st.write("")
                    if st.button("ذخیره فیلتر فعلی", key=f"{key}__save", use_container_width=True):
                        if view_name.strip():
                            on_save(view_name.strip(), _current_state(key, columns))
                            st.success("فیلتر ذخیره شد.")
                        else:
                            st.error("نام فیلتر را وارد کنید.")

    state = _current_state(key, columns)
    out = tv.filter_rows(df, state["search"], state["rules"])
    out = tv.select_columns(out, state["columns"])
    st.caption(f"{len(out)} از {len(df)} ردیف")

    config = {}
    if freeze_column in out.columns:
        config[freeze_column] = st.column_config.TextColumn(freeze_column, pinned=True)
    st.dataframe(out, use_container_width=True, height=height, column_config=config or None, hide_index=True)
    return out


def _current_state(key: str, columns: list[str]) -> dict:
    rules = []
    for i in range(RULE_SLOTS):
        column = st.session_state.get(f"{key}__rcol_{i}", "")
        if column:
            rules.append(
                {
                    "column": column,
                    "op": st.session_state.get(f"{key}__rop_{i}", "contains"),
                    "value": st.session_state.get(f"{key}__rval_{i}", ""),
                }
            )
    selected = st.session_state.get(f"{key}__columns") or columns
    return {
        "search": st.session_state.get(f"{key}__search", ""),
        "rules": rules,
        "columns": [c for c in selected if c in columns],
    }

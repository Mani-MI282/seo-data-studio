"""Pure table operations for result tables: search, multi-column filters, column selection, export.

No Streamlit and no I/O here, so every rule is unit-tested. The UI lives in ui/views/table_tools.py.
"""

from __future__ import annotations

import pandas as pd

from services.ingest import num

OPERATORS = {
    "contains": "شامل",
    "not_contains": "شامل نیست",
    "equals": "برابر با",
    "empty": "خالی است",
    "not_empty": "خالی نیست",
    "gt": "بزرگ‌تر از (عددی)",
    "ge": "بزرگ‌تر یا برابر (عددی)",
    "lt": "کوچک‌تر از (عددی)",
    "le": "کوچک‌تر یا برابر (عددی)",
}
NUMERIC_OPS = {"gt", "ge", "lt", "le"}
TEXT_OPS = {"contains", "not_contains", "equals", "empty", "not_empty"}
_BLANKS = {"", "nan", "none"}


def _as_text(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip()


def _apply_rule(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
    column = rule.get("column")
    op = rule.get("op")
    value = str(rule.get("value", "") or "").strip()
    if column not in df.columns or op not in OPERATORS:
        return df  # an unknown rule does not silently hide rows
    col = df[column]
    if op == "empty":
        mask = _as_text(col).str.lower().isin(_BLANKS)
    elif op == "not_empty":
        mask = ~_as_text(col).str.lower().isin(_BLANKS)
    elif op in NUMERIC_OPS:
        if not value:
            return df
        threshold = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
        if pd.isna(threshold):
            return df.iloc[0:0]
        numbers = num(col)
        mask = {
            "gt": numbers > threshold,
            "ge": numbers >= threshold,
            "lt": numbers < threshold,
            "le": numbers <= threshold,
        }[op]
    else:
        if not value:
            return df
        text = _as_text(col)
        if op == "contains":
            mask = text.str.contains(value, case=False, regex=False, na=False)
        elif op == "not_contains":
            mask = ~text.str.contains(value, case=False, regex=False, na=False)
        else:  # equals
            mask = text.str.lower() == value.lower()
    return df[mask.fillna(False).astype(bool)]


def filter_rows(df: pd.DataFrame, search: str = "", rules: list[dict] | None = None) -> pd.DataFrame:
    """Rows matching the free-text search (any column) AND every rule (AND semantics)."""
    out = df
    term = str(search or "").strip()
    if term:
        blob = out.astype(str).agg(" ".join, axis=1).str.lower()
        out = out[blob.str.contains(term.lower(), regex=False, na=False)]
    for rule in rules or []:
        out = _apply_rule(out, rule)
    return out


def select_columns(df: pd.DataFrame, columns: list[str] | None) -> pd.DataFrame:
    """Keep only the requested columns, in the requested order. Unknown names are ignored.
    An empty or missing list means all columns."""
    if not columns:
        return df
    keep = [c for c in columns if c in df.columns]
    return df[keep] if keep else df


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """UTF-8 with BOM so Excel opens Persian text correctly."""
    return df.to_csv(index=False).encode("utf-8-sig")

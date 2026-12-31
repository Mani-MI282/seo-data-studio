"""Ready filters on crawl results + one-click task creation."""

from __future__ import annotations

from typing import Callable

import pandas as pd

from services.ingest import num

FILTERS = {
    "http_4xx": {
        "label": "خطای HTTP ≥۴۰۰",
        "priority": "بالا",
        "apply": lambda d: d[num(d["status"]) >= 400] if "status" in d.columns else d.iloc[0:0],
    },
    "missing_title": {
        "label": "بدون Title",
        "priority": "بالا",
        "apply": lambda d: (
            d[d["title"].astype(str).str.strip().isin(["", "nan", "None"])] if "title" in d.columns else d.iloc[0:0]
        ),
    },
    "missing_h1": {
        "label": "بدون H1",
        "priority": "متوسط",
        "apply": lambda d: (
            d[d["h1"].astype(str).str.strip().isin(["", "nan", "None"])] if "h1" in d.columns else d.iloc[0:0]
        ),
    },
    "missing_meta": {
        "label": "بدون Meta Description",
        "priority": "متوسط",
        "apply": lambda d: (
            d[d["meta"].astype(str).str.strip().isin(["", "nan", "None"])] if "meta" in d.columns else d.iloc[0:0]
        ),
    },
    "thin_content": {
        "label": "کم‌محتوا (کلمه < ۵۰)",
        "priority": "متوسط",
        "apply": lambda d: d[num(d["word_count"]) < 50] if "word_count" in d.columns else d.iloc[0:0],
    },
    "deep_pages": {
        "label": "عمق خزش > ۴",
        "priority": "پایین",
        "apply": lambda d: d[num(d["depth"]) > 4] if "depth" in d.columns else d.iloc[0:0],
    },
}


def apply_filter(df: pd.DataFrame, key: str) -> pd.DataFrame:
    fn = FILTERS.get(key)
    if not fn:
        return df.iloc[0:0]
    try:
        return fn["apply"](df).copy()
    except Exception:
        return df.iloc[0:0]


def create_tasks_from_filter(
    project_id: int,
    df: pd.DataFrame,
    filter_key: str,
    add_record: Callable,
    existing_tasks: list[dict] | None = None,
    limit: int = 50,
) -> int:
    """Create task records for filtered rows; skip duplicate URL+title."""
    subset = apply_filter(df, filter_key).head(limit)
    if subset is None or len(subset) == 0:
        return 0
    meta = FILTERS[filter_key]
    existing = existing_tasks or []
    existing_keys = {(str(t.get("url", "")), str(t.get("title", ""))) for t in existing}
    created = 0
    for _, row in subset.iterrows():
        url = str(row.get("url") or row.get("final_url") or "")
        title = f"{meta['label']}: {url[:80]}"
        key = (url, title)
        if key in existing_keys:
            continue
        add_record(
            project_id,
            "task",
            {
                "title": title,
                "url": url,
                "text": f"فیلتر آماده: {meta['label']}\nstatus={row.get('status','')}\ntitle={row.get('title','')}\nh1={row.get('h1','')}",
                "owner": "",
                "priority": meta["priority"],
                "status": "جدید",
                "due": "",
                "source": f"filter:{filter_key}",
            },
        )
        existing_keys.add(key)
        created += 1
    return created

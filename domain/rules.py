"""Ready-made rules that turn crawl rows into prioritised tasks.

A rule is evaluated only when its columns exist. If a column is missing the result is
"قابل ارزیابی نیست" and no task is created, so missing data is never reported as a problem.
Each task carries rule_key. A task is never created twice for the same URL and rule, even
if its title changes.
"""

from __future__ import annotations

import pandas as pd

from services.ingest import num

NOT_EVALUABLE = "قابل ارزیابی نیست"
MAX_TASKS_PER_RUN = 50
_BLANKS = {"", "nan", "none"}

RULES = {
    "http_error": {
        "label": "خطای HTTP (۴xx و ۵xx)",
        "priority": "بالا",
        "needs": ["status"],
        "action": "صفحه را بررسی و اصلاح یا ریدایرکت کنید",
    },
    "empty_title": {
        "label": "عنوان خالی",
        "priority": "بالا",
        "needs": ["title"],
        "action": "عنوان مناسب و یکتا بنویسید",
    },
    "thin_content": {
        "label": "محتوای نازک (کمتر از ۵۰ کلمه)",
        "priority": "متوسط",
        "needs": ["word_count"],
        "action": "محتوای مفیدتری اضافه کنید یا صفحه را ادغام کنید",
    },
}


def evaluable(df: pd.DataFrame, rule_key: str) -> bool:
    rule = RULES.get(rule_key)
    return bool(rule) and df is not None and all(c in df.columns for c in rule["needs"])


def matches(df: pd.DataFrame, rule_key: str) -> pd.Series:
    """Boolean mask of rows that break the rule. Caller must check evaluable() first."""
    if rule_key == "http_error":
        return num(df["status"]) >= 400
    if rule_key == "empty_title":
        return df["title"].astype(str).str.strip().str.lower().isin(_BLANKS)
    if rule_key == "thin_content":
        return num(df["word_count"]) < 50
    raise ValueError(f"unknown rule: {rule_key}")


def build_tasks(df: pd.DataFrame, rule_key: str, existing_tasks: list[dict] | None = None) -> dict:
    """Return {"status": "ok"|"not_evaluable", "tasks": [...], "skipped_duplicates": n}.

    Tasks use the same shape as filters_tasks, so they appear in the normal task list.
    """
    if not evaluable(df, rule_key):
        return {"status": "not_evaluable", "reason": NOT_EVALUABLE, "tasks": [], "skipped_duplicates": 0}
    rule = RULES[rule_key]
    seen = {(str(t.get("url", "")), str(t.get("rule_key", ""))) for t in (existing_tasks or []) if t.get("rule_key")}
    tasks, skipped = [], 0
    rows = df[matches(df, rule_key)]
    for _, row in rows.iterrows():
        url = str(row.get("url") or row.get("final_url") or "")
        if not url:
            continue
        if (url, rule_key) in seen:
            skipped += 1
            continue
        seen.add((url, rule_key))
        tasks.append(
            {
                "title": f"{rule['label']}: {url[:80]}",
                "url": url,
                "text": f"{rule['action']}\nstatus={row.get('status', '')}\ntitle={row.get('title', '')}",
                "owner": "",
                "priority": rule["priority"],
                "status": "جدید",
                "due": "",
                "source": f"rule:{rule_key}",
                "rule_key": rule_key,
            }
        )
        if len(tasks) >= MAX_TASKS_PER_RUN:
            break
    return {"status": "ok", "tasks": tasks, "skipped_duplicates": skipped}

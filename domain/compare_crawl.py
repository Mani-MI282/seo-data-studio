"""Compare two crawl snapshots: new/removed URLs, title/status/meta/h1 changes."""

from __future__ import annotations

import pandas as pd


def _norm_url(s: str) -> str:
    return str(s or "").strip()


def _as_url_table(part: pd.DataFrame) -> pd.DataFrame:
    """Index is the normalised URL. Return one 'url' column, dropping the source 'url' column
    so the result never has two columns with the same name."""
    out = part.drop(columns=[c for c in part.columns if c == "url"], errors="ignore")
    out.index.name = "url"
    return out.reset_index()


def compare_crawls(old_df: pd.DataFrame, new_df: pd.DataFrame, url_col: str = "url") -> dict[str, pd.DataFrame]:
    if url_col not in old_df.columns or url_col not in new_df.columns:
        raise ValueError("هر دو خزش باید ستون url داشته باشند")

    o = old_df.copy()
    n = new_df.copy()
    o["_u"] = o[url_col].map(_norm_url)
    n["_u"] = n[url_col].map(_norm_url)
    o = o.drop_duplicates("_u", keep="last").set_index("_u")
    n = n.drop_duplicates("_u", keep="last").set_index("_u")

    old_set, new_set = set(o.index), set(n.index)
    added = sorted(new_set - old_set)
    removed = sorted(old_set - new_set)
    common = sorted(old_set & new_set)

    out: dict[str, pd.DataFrame] = {
        "URLهای جدید": (_as_url_table(n.loc[added]) if added else pd.DataFrame(columns=["url"])),
        "URLهای حذف‌شده از پوشش": (_as_url_table(o.loc[removed]) if removed else pd.DataFrame(columns=["url"])),
    }

    change_rows = []
    fields = [c for c in ("title", "meta", "h1", "status", "canonical") if c in o.columns and c in n.columns]
    for u in common:
        row = {"url": u}
        changed = False
        for f in fields:
            a = str(o.at[u, f] if f in o.columns else "")
            b = str(n.at[u, f] if f in n.columns else "")
            if a != b:
                row[f"{f}_قدیم"] = a
                row[f"{f}_جدید"] = b
                changed = True
        if changed:
            change_rows.append(row)
    out["تغییرات محتوا/وضعیت"] = pd.DataFrame(change_rows)

    out["خلاصه"] = pd.DataFrame(
        [
            {"شاخص": "پوشش قدیم", "مقدار": len(old_set)},
            {"شاخص": "پوشش جدید", "مقدار": len(new_set)},
            {"شاخص": "جدید", "مقدار": len(added)},
            {"شاخص": "خارج از پوشش جدید", "مقدار": len(removed)},
            {"شاخص": "با تغییر فیلد", "مقدار": len(change_rows)},
        ]
    )
    return out

"""Screaming Frog CSV/XLSX column mapping → studio crawl-like frame."""
from __future__ import annotations
import pandas as pd

# Frog header → internal
FROG_MAP = {
    "Address": "url",
    "URL": "url",
    "Status Code": "status",
    "Status Code_1": "status",
    "Title 1": "title",
    "Title": "title",
    "Meta Description 1": "meta_description",
    "Meta Description": "meta_description",
    "H1-1": "h1",
    "H1": "h1",
    "Canonical Link Element 1": "canonical",
    "Canonical": "canonical",
    "Indexability": "indexability",
    "Word Count": "word_count",
    "Crawl Depth": "depth",
    "Inlinks": "inlinks",
    "Outlinks": "outlinks",
    "Content Type": "content_type",
    "Response Time": "response_time",
}

def is_frog_headers(columns) -> bool:
    cols = {str(c).strip() for c in columns}
    return "Address" in cols or ({"Status Code", "Title 1"} <= cols)

def normalize_frog(df: pd.DataFrame) -> pd.DataFrame:
    rename = {}
    for c in df.columns:
        key = str(c).strip()
        if key in FROG_MAP:
            rename[c] = FROG_MAP[key]
    out = df.rename(columns=rename).copy()
    if "url" not in out.columns:
        # try first column
        out = out.rename(columns={out.columns[0]: "url"})
    if "status" in out.columns:
        out["status"] = pd.to_numeric(out["status"], errors="coerce")
    if "word_count" in out.columns:
        out["word_count"] = pd.to_numeric(out["word_count"], errors="coerce")
    if "depth" in out.columns:
        out["depth"] = pd.to_numeric(out["depth"], errors="coerce")
    return out

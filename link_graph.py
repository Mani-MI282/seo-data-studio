"""Lightweight internal-link graph summary (no heavy viz dependency)."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import pandas as pd


def summarize_links(links_df: pd.DataFrame, max_nodes: int = 40) -> dict[str, Any]:
    if links_df is None or len(links_df) == 0:
        return {"nodes": [], "edges_sample": [], "top_targets": [], "top_sources": [], "orphans_hint": []}

    df = links_df.copy()
    if "type" in df.columns:
        df = df[df["type"].astype(str).str.lower().eq("internal")]
    if not len(df):
        return {"nodes": [], "edges_sample": [], "top_targets": [], "top_sources": [], "orphans_hint": []}

    src_col = "source" if "source" in df.columns else df.columns[0]
    tgt_col = "target" if "target" in df.columns else df.columns[1]

    in_count = Counter(df[tgt_col].astype(str))
    out_count = Counter(df[src_col].astype(str))
    nodes = set(list(in_count) + list(out_count))

    # importance = inlinks
    ranked = sorted(nodes, key=lambda u: in_count[u], reverse=True)[:max_nodes]
    node_rows = [
        {"url": u, "inlinks": in_count[u], "outlinks": out_count[u]} for u in ranked
    ]
    top_targets = node_rows[:15]
    top_sources = sorted(
        [{"url": u, "outlinks": out_count[u], "inlinks": in_count[u]} for u in nodes],
        key=lambda x: x["outlinks"],
        reverse=True,
    )[:15]

    # low inlink pages among those that appear as source (crawled)
    low_in = [
        {"url": u, "inlinks": in_count[u], "outlinks": out_count[u]}
        for u in nodes
        if out_count[u] > 0 and in_count[u] <= 1
    ]
    low_in = sorted(low_in, key=lambda x: x["inlinks"])[:20]

    edges = df[[src_col, tgt_col]].astype(str).head(200)
    if "anchor" in df.columns:
        edges = df[[src_col, tgt_col, "anchor"]].astype(str).head(200)

    return {
        "nodes": node_rows,
        "edges_sample": edges.to_dict(orient="records"),
        "top_targets": top_targets,
        "top_sources": top_sources,
        "low_inlink": low_in,
        "total_internal_edges": len(df),
        "unique_nodes": len(nodes),
    }

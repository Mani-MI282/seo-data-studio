"""Global search across projects, snapshots, rows and records."""
from __future__ import annotations

import json

import pandas as pd

import db
from services import insights

SEARCH_COLUMNS = [
    "url",
    "source",
    "target",
    "broken",
    "title",
    "query",
    "anchor",
    "h1",
    "meta",
    "redirect",
    "canonical",
]


def _like_pattern(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _project_clause(all_projects: bool, project_id: int | None) -> tuple[str, tuple]:
    if all_projects or project_id is None:
        return "", ()
    return " AND project=?", (project_id,)


def _empty(query: str) -> dict:
    return {"query": query, "projects": [], "snapshots": [], "records": [], "rows": []}


def global_search(project_id: int | None, query: str, all_projects: bool = False, limit: int = 6) -> dict:
    query = (query or "").strip()
    if len(query) < 2:
        return _empty(query)

    pattern = _like_pattern(query)
    result = _empty(query)
    project_names = {row["id"]: row["name"] for row in db.query("SELECT id,name FROM projects")}

    result["projects"] = db.query(
        "SELECT id,name,domain,client FROM projects "
        "WHERE name LIKE ? ESCAPE '\\' OR domain LIKE ? ESCAPE '\\' OR client LIKE ? ESCAPE '\\' "
        "ORDER BY id DESC LIMIT ?",
        (pattern, pattern, pattern, limit),
    )

    clause, clause_args = _project_clause(all_projects, project_id)
    result["snapshots"] = db.query(
        "SELECT id,project,name,kind,created,filename FROM snapshots WHERE "
        "(name LIKE ? ESCAPE '\\' OR filename LIKE ? ESCAPE '\\' OR rows LIKE ? ESCAPE '\\')"
        + clause
        + " ORDER BY id DESC LIMIT ?",
        (pattern, pattern, pattern, *clause_args, limit),
    )

    record_rows = db.query(
        "SELECT id,project,kind,payload,created FROM records WHERE payload LIKE ? ESCAPE '\\'"
        + clause
        + " ORDER BY id DESC LIMIT ?",
        (pattern, *clause_args, limit),
    )
    for row in record_rows:
        try:
            payload = json.loads(row["payload"])
        except (TypeError, ValueError):
            continue
        page, params = insights.record_page(row["kind"], payload)
        result["records"].append(
            {
                "id": row["id"],
                "project": row["project"],
                "project_name": project_names.get(row["project"], ""),
                "kind": row["kind"],
                "kind_label": insights.RECORD_LABELS.get(row["kind"], row["kind"]),
                "title": insights.record_title(row["kind"], payload),
                "meta": insights.record_meta(row["kind"], payload),
                "created": row["created"],
                "page": page,
                "params": params,
            }
        )

    row_snapshots = db.query(
        "SELECT id,project,name,kind,created,filename FROM snapshots WHERE rows LIKE ? ESCAPE '\\'"
        + clause
        + " ORDER BY id DESC LIMIT 6",
        (pattern, *clause_args),
    )
    for snapshot in row_snapshots:
        try:
            frame = db.load_snapshot(snapshot["id"])
        except Exception:
            continue
        columns = [c for c in SEARCH_COLUMNS if c in frame.columns]
        if not columns:
            continue
        mask = pd.Series(False, index=frame.index)
        for column in columns:
            mask |= frame[column].astype(str).str.contains(query, case=False, na=False, regex=False)
        matches = frame[mask].head(limit)
        for _, row in matches.iterrows():
            url = ""
            for candidate in ("url", "source", "target", "broken", "redirect", "canonical"):
                if candidate in row and str(row[candidate]).strip():
                    url = str(row[candidate]).strip()
                    break
            label = ""
            for candidate in ("title", "query", "anchor", "h1", "meta", "url"):
                if candidate in row and str(row[candidate]).strip():
                    label = str(row[candidate]).strip()
                    break
            matched_columns = [c for c in columns if query.lower() in str(row[c]).lower()]
            result["rows"].append(
                {
                    "snapshot_id": snapshot["id"],
                    "snapshot_name": snapshot.get("name") or snapshot.get("filename") or f"Snapshot #{snapshot['id']}",
                    "project": snapshot["project"],
                    "project_name": project_names.get(snapshot["project"], ""),
                    "kind": snapshot.get("kind"),
                    "kind_label": insights.KIND_LABELS.get(snapshot.get("kind"), snapshot.get("kind") or ""),
                    "url": url,
                    "label": label or url or "—",
                    "matched": matched_columns,
                }
            )
    return result


def total_results(result: dict) -> int:
    return sum(len(result.get(key, [])) for key in ("projects", "snapshots", "records", "rows"))

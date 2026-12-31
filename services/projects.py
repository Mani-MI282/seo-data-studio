"""Project lifecycle: create, edit, archive, delete (with confirmation), import history, mapping templates.

Every destructive operation here is guarded in code, not only in the UI:
- deleting a project requires the exact project name as confirmation;
- archived projects are hidden from the active list but keep their data;
- deleting a project removes its snapshots, records and mapping templates.
"""

from __future__ import annotations

import json
import re

from services import db

SITE_TYPES = ["", "blog", "ecommerce", "corporate", "news", "other"]
LANGUAGES = ["fa", "en", "ar", "mixed"]
MAX_NAME = 120


def _clean_text(value, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def normalize_domain(value: str) -> str:
    """Store a bare host: no scheme, no path, no trailing slash, lower case."""
    v = str(value or "").strip().lower()
    v = re.sub(r"^https?://", "", v)
    v = v.split("/", 1)[0].strip()
    return v[:200]


def _validate(name, site_type, language):
    clean_name = _clean_text(name, MAX_NAME)
    if not clean_name:
        raise ValueError("نام پروژه نمی‌تواند خالی باشد.")
    if site_type not in SITE_TYPES:
        raise ValueError("نوع سایت معتبر نیست.")
    if language not in LANGUAGES:
        raise ValueError("زبان معتبر نیست.")
    return clean_name


def create_project(name, domain="", client="", site_type="", language="fa") -> int:
    clean_name = _validate(name, site_type, language)
    return db.execute(
        "INSERT INTO projects(name,domain,client,created,site_type,language,exclude_patterns,archived) "
        "VALUES(?,?,?,?,?,?,?,0)",
        (clean_name, normalize_domain(domain), _clean_text(client), db.now(), site_type, language, ""),
    )


def get_project(project_id: int) -> dict | None:
    rows = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    return rows[0] if rows else None


def update_project(project_id: int, *, name, domain, client, site_type, language, exclude_patterns="") -> None:
    if get_project(project_id) is None:
        raise ValueError("پروژه پیدا نشد.")
    clean_name = _validate(name, site_type, language)
    excludes = "\n".join(line.strip() for line in str(exclude_patterns or "").splitlines() if line.strip())
    db.execute(
        "UPDATE projects SET name=?, domain=?, client=?, site_type=?, language=?, exclude_patterns=? WHERE id=?",
        (
            clean_name,
            normalize_domain(domain),
            _clean_text(client),
            site_type,
            language,
            excludes,
            project_id,
        ),
    )


def set_archived(project_id: int, archived: bool) -> None:
    if get_project(project_id) is None:
        raise ValueError("پروژه پیدا نشد.")
    db.execute("UPDATE projects SET archived=? WHERE id=?", (1 if archived else 0, project_id))


def list_active() -> list[dict]:
    return db.query("SELECT * FROM projects WHERE COALESCE(archived,0)=0 ORDER BY id DESC")


def list_all() -> list[dict]:
    return db.query("SELECT * FROM projects ORDER BY COALESCE(archived,0), id DESC")


def delete_project(project_id: int, confirm_name: str) -> None:
    """Permanently delete a project and its data. `confirm_name` must equal the project name exactly."""
    project = get_project(project_id)
    if project is None:
        raise ValueError("پروژه پیدا نشد.")
    if (confirm_name or "").strip() != project["name"]:
        raise ValueError("برای حذف، نام دقیق پروژه را وارد کنید.")
    with db.conn() as c:
        for table in ("records", "snapshots", "mappings"):
            c.execute(f"DELETE FROM {table} WHERE project=?", (project_id,))
        c.execute("DELETE FROM projects WHERE id=?", (project_id,))


def list_imports(project_id: int) -> list[dict]:
    """Import history: every snapshot of the project, newest first, without the data payload."""
    return db.query(
        "SELECT id,name,kind,created,digest FROM snapshots WHERE project=? ORDER BY id DESC",
        (project_id,),
    )


def delete_snapshot(project_id: int, snapshot_id: int) -> None:
    rows = db.query("SELECT id FROM snapshots WHERE id=? AND project=?", (snapshot_id, project_id))
    if not rows:
        raise ValueError("این نوبت ورود در این پروژه پیدا نشد.")
    db.execute("DELETE FROM snapshots WHERE id=? AND project=?", (snapshot_id, project_id))


def save_mapping(project_id: int, name: str, mapping: dict) -> int:
    """Store a column mapping template ({target_field: source_column}) for reuse on this project."""
    clean_name = _clean_text(name, 80)
    if not clean_name:
        raise ValueError("نام الگو را وارد کنید.")
    payload = {k: v for k, v in (mapping or {}).items() if v}
    if not payload:
        raise ValueError("حداقل یک ستون را نگاشت کنید.")
    return db.execute(
        "INSERT INTO mappings(project,name,payload) VALUES(?,?,?)",
        (project_id, clean_name, json.dumps(payload, ensure_ascii=False)),
    )


def list_mappings(project_id: int) -> list[dict]:
    rows = db.query("SELECT id,name,payload FROM mappings WHERE project=? ORDER BY id DESC", (project_id,))
    for r in rows:
        r["mapping"] = json.loads(r.pop("payload") or "{}")
    return rows


VIEW_KIND = "saved_table_view"


def save_view(project_id: int, name: str, state: dict) -> int:
    """Store a named table view (search, filter rules, visible columns) for this project."""
    clean_name = _clean_text(name, 80)
    if not clean_name:
        raise ValueError("نام فیلتر را وارد کنید.")
    payload = {
        "name": clean_name,
        "search": str(state.get("search", ""))[:200],
        "rules": list(state.get("rules", []))[:10],
        "columns": list(state.get("columns", []))[:100],
    }
    return db.add_record(project_id, VIEW_KIND, payload)


def list_views(project_id: int) -> list[dict]:
    return db.records(project_id, VIEW_KIND)


def delete_view(project_id: int, view_id: int) -> None:
    db.delete_record(project_id, VIEW_KIND, view_id)

"""Project backup and restore as a ZIP.

Layout inside the ZIP:
  project.json           project row, snapshot metadata, records, mappings
  snapshots/<n>.json     snapshot rows as pandas JSON (orient=table), exact dtypes
  snapshots/<n>.csv      the same rows as CSV for people to open in Excel

Restore writes into the current database with NEW ids and remaps every reference.
It never overwrites an existing project. A bad or foreign ZIP is rejected before any write.
"""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import pandas as pd

from services import db

FORMAT = "seo-studio-project-backup"
VERSION = 1
MAX_MEMBER_BYTES = 200 * 1024 * 1024


class BackupError(ValueError):
    pass


def _project_row(project_id: int) -> dict:
    rows = db.query("SELECT * FROM projects WHERE id=?", (project_id,))
    if not rows:
        raise BackupError("پروژه پیدا نشد.")
    return dict(rows[0])


def export_project(project_id: int) -> bytes:
    project = _project_row(project_id)
    snaps = db.query(
        "SELECT id,name,kind,created,filename,digest,rows FROM snapshots WHERE project=? ORDER BY id",
        (project_id,),
    )
    kinds = ["task", "note", "war_log", "rule", "extract_pattern", "project_note", "saved_table_view", "page"]
    records = {k: db.records(project_id, k) for k in kinds}
    mappings = [dict(r) for r in db.query("SELECT name,payload FROM mappings WHERE project=?", (project_id,))]

    manifest_snaps = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, s in enumerate(snaps):
            df = pd.read_json(io.StringIO(s["rows"]), orient="table")
            z.writestr(f"snapshots/{i:04d}.json", s["rows"])
            z.writestr(f"snapshots/{i:04d}.csv", df.to_csv(index=False).encode("utf-8-sig"))
            manifest_snaps.append(
                {
                    "file": f"snapshots/{i:04d}.json",
                    "name": s["name"],
                    "kind": s["kind"],
                    "created": s["created"],
                    "filename": s["filename"],
                    "digest": s["digest"],
                    "rows_count": int(len(df)),
                }
            )
        payload = {
            "format": FORMAT,
            "version": VERSION,
            "project": {k: project.get(k) for k in ("name", "domain", "client", "created")}
            | {k: project.get(k) for k in ("site_type", "language", "exclude_patterns", "archived") if k in project},
            "snapshots": manifest_snaps,
            "records": records,
            "mappings": mappings,
        }
        z.writestr("project.json", json.dumps(payload, ensure_ascii=False, indent=2))
    return buf.getvalue()


def _read_manifest(blob: bytes) -> tuple[dict, zipfile.ZipFile]:
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile as exc:
        raise BackupError("فایل ZIP معتبر نیست.") from exc
    if "project.json" not in z.namelist():
        raise BackupError("این ZIP بکاپ پروژه نیست (project.json ندارد).")
    for info in z.infolist():
        if info.file_size > MAX_MEMBER_BYTES:
            raise BackupError("یکی از فایل‌های ZIP بیش از حد بزرگ است.")
    manifest = json.loads(z.read("project.json").decode("utf-8"))
    if manifest.get("format") != FORMAT:
        raise BackupError("فرمت بکاپ شناخته‌شده نیست.")
    if int(manifest.get("version", 0)) > VERSION:
        raise BackupError("این بکاپ از نسخه‌ای جدیدتر از برنامه است.")
    for s in manifest.get("snapshots", []):
        if s["file"] not in z.namelist():
            raise BackupError(f"فایل snapshot گم شده: {s['file']}")
    return manifest, z


def restore_project(blob: bytes) -> int:
    """Restore a backup as a NEW project. Returns the new project id.
    Validation happens before any write, so a bad file leaves the database unchanged."""
    manifest, z = _read_manifest(blob)
    snaps_payload = []
    for s in manifest.get("snapshots", []):
        text = z.read(s["file"]).decode("utf-8")
        pd.read_json(io.StringIO(text), orient="table")  # raises if not a valid table
        snaps_payload.append((s, text))

    proj = manifest.get("project") or {}
    if not proj.get("name"):
        raise BackupError("نام پروژه در بکاپ نیست.")

    db.init()
    pid = db.execute(
        "INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)",
        (f"{proj['name']} (بازیابی)", proj.get("domain"), proj.get("client"), db.now()),
    )
    extra = {k: proj[k] for k in ("site_type", "language", "exclude_patterns", "archived") if k in proj}
    for col, val in extra.items():
        db.execute(f"UPDATE projects SET {col}=? WHERE id=?", (val, pid))

    for s, text in snaps_payload:
        db.execute(
            "INSERT INTO snapshots(project,name,kind,created,rows,filename,digest) VALUES(?,?,?,?,?,?,?)",
            (pid, s["name"], s["kind"], s["created"], text, s.get("filename"), s.get("digest")),
        )
    for kind, items in (manifest.get("records") or {}).items():
        for item in reversed(items):  # records() returns newest first
            item = {k: v for k, v in item.items() if k not in ("id", "created")}
            db.execute(
                "INSERT INTO records(project,kind,payload,created) VALUES(?,?,?,?)",
                (pid, kind, json.dumps(item, ensure_ascii=False), db.now()),
            )
    for m in manifest.get("mappings") or []:
        db.execute("INSERT INTO mappings(project,name,payload) VALUES(?,?,?)", (pid, m["name"], m["payload"]))
    return pid


def count_summary(manifest: dict) -> dict[str, Any]:
    return {
        "name": manifest["project"].get("name"),
        "snapshots": len(manifest.get("snapshots", [])),
        "records": {k: len(v) for k, v in (manifest.get("records") or {}).items()},
    }

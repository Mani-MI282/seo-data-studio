"""SQLite storage, versioned migrations, settings and backups.

The original v1 schema is preserved as migration 1. New tables and indexes are
added only through idempotent, versioned migrations, and an automatic backup is
taken before migrating a database that already contains user data.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

DATA = Path(os.environ.get("SEO_DATA_DIR", Path(__file__).parent / "data"))
DB_NAME = "studio.sqlite3"

DEFAULT_PREFERENCES = {
    "theme": "system",
    "accent": "#2563EB",
    "font_size": "medium",
    "compact_tables": False,
    "sidebar_collapsed": False,
    "hidden_pages": [],
    "default_page": "dashboard",
    "default_project": None,
}


def data_dir() -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    return DATA


def db_path() -> Path:
    return data_dir() / DB_NAME


def backups_dir() -> Path:
    path = data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Migrations
# ---------------------------------------------------------------------------
def _migration_1_base_schema(c: sqlite3.Connection) -> None:
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            domain TEXT,
            client TEXT,
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS snapshots(
            id INTEGER PRIMARY KEY,
            project INTEGER REFERENCES projects(id),
            name TEXT,
            kind TEXT,
            created TEXT,
            rows TEXT,
            filename TEXT
        );
        CREATE TABLE IF NOT EXISTS records(
            id INTEGER PRIMARY KEY,
            project INTEGER REFERENCES projects(id),
            kind TEXT,
            payload TEXT,
            created TEXT
        );
        CREATE TABLE IF NOT EXISTS mappings(
            id INTEGER PRIMARY KEY,
            project INTEGER REFERENCES projects(id),
            name TEXT,
            payload TEXT
        );
        """
    )


def _migration_2_settings_and_indexes(c: sqlite3.Connection) -> None:
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS app_settings(
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_snapshots_project ON snapshots(project);
        CREATE INDEX IF NOT EXISTS idx_records_project_kind ON records(project, kind);
        """
    )


MIGRATIONS = [
    (1, "base_schema", _migration_1_base_schema),
    (2, "settings_and_indexes", _migration_2_settings_and_indexes),
]


def _user_tables() -> set[str]:
    if not db_path().exists():
        return set()
    try:
        with closing(conn()) as c:
            rows = c.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            return {r["name"] for r in rows}
    except sqlite3.DatabaseError:
        return set()


def applied_migrations() -> list[int]:
    tables = _user_tables()
    if "schema_migrations" not in tables:
        return []
    with closing(conn()) as c:
        return [r["version"] for r in c.execute("SELECT version FROM schema_migrations ORDER BY version")]


def init() -> None:
    """Create or migrate the local database without touching existing data."""
    data_dir()
    existing = _user_tables()
    with closing(conn()) as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations("
            "version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        c.commit()
        applied = {r["version"] for r in c.execute("SELECT version FROM schema_migrations")}

    pending = [m for m in MIGRATIONS if m[0] not in applied]
    if not pending:
        return

    # Never migrate a database that already contains user tables without a backup.
    if existing - {"schema_migrations"}:
        create_backup(f"pre-migration-v{pending[0][0]}")

    for version, name, migrate in pending:
        with closing(conn()) as c:
            migrate(c)
            c.execute(
                "INSERT INTO schema_migrations(version, name, applied_at) VALUES(?,?,?)",
                (version, name, now()),
            )
            c.commit()


# ---------------------------------------------------------------------------
# Backups
# ---------------------------------------------------------------------------
def create_backup(reason: str = "manual") -> Path:
    """Create a consistent SQLite backup inside data/backups/."""
    safe_reason = re.sub(r"[^a-zA-Z0-9_-]+", "-", reason).strip("-") or "backup"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = backups_dir() / f"studio-{stamp}-{safe_reason}.sqlite3"
    with closing(conn()) as src, closing(sqlite3.connect(dest)) as dst:
        src.backup(dst)
    return dest


def list_backups() -> list[dict]:
    items: list[dict] = []
    for path in sorted(backups_dir().glob("studio-*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = path.stat()
        parts = path.stem.split("-", 4)
        reason = parts[4] if len(parts) > 4 and parts[4] else "backup"
        items.append(
            {
                "name": path.name,
                "path": str(path),
                "size": stat.st_size,
                "created": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "reason": reason,
            }
        )
    return items


def checkpoint() -> None:
    with closing(conn()) as c:
        c.execute("PRAGMA wal_checkpoint(FULL)")
        c.commit()


def read_db_bytes() -> bytes:
    checkpoint()
    return db_path().read_bytes()


# ---------------------------------------------------------------------------
# Queries and CRUD (v1-compatible)
# ---------------------------------------------------------------------------
def query(sql: str, args=()) -> list[dict]:
    with closing(conn()) as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def execute(sql: str, args=()):
    with closing(conn()) as c:
        cursor = c.execute(sql, args)
        c.commit()
        return cursor.lastrowid


def save_snapshot(p, name, kind, df, filename):
    return execute(
        "INSERT INTO snapshots(project,name,kind,created,rows,filename) VALUES(?,?,?,?,?,?)",
        (p, name, kind, now(), df.to_json(orient="table", force_ascii=False, date_format="iso"), filename),
    )


def load_snapshot(id):
    from io import StringIO

    r = query("SELECT * FROM snapshots WHERE id=?", (id,))[0]
    return pd.read_json(StringIO(r["rows"]), orient="table")


def snapshots(project: int) -> list[dict]:
    return query(
        "SELECT id,name,kind,created,filename,"
        "COALESCE(json_array_length(rows, '$.data'), 0) AS row_count "
        "FROM snapshots WHERE project=? ORDER BY id DESC",
        (project,),
    )


def add_record(p, kind, payload):
    return execute(
        "INSERT INTO records(project,kind,payload,created) VALUES(?,?,?,?)",
        (p, kind, json.dumps(payload, ensure_ascii=False), now()),
    )


def records(p, kind):
    return [
        dict(id=r["id"], created=r["created"], **json.loads(r["payload"]))
        for r in query(
            "SELECT * FROM records WHERE project=? AND kind=? ORDER BY id DESC", (p, kind)
        )
    ]


def all_records(p: int) -> list[dict]:
    return [
        dict(id=r["id"], kind=r["kind"], created=r["created"], **json.loads(r["payload"]))
        for r in query("SELECT * FROM records WHERE project=? ORDER BY id DESC", (p,))
    ]


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def get_setting(key: str, default=None):
    rows = query("SELECT value FROM app_settings WHERE key=?", (key,))
    if not rows:
        return default
    try:
        return json.loads(rows[0]["value"])
    except (TypeError, ValueError):
        return default


def set_setting(key: str, value) -> None:
    with closing(conn()) as c:
        c.execute(
            "INSERT INTO app_settings(key,value,updated) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
            (key, json.dumps(value, ensure_ascii=False), now()),
        )
        c.commit()


def get_preferences() -> dict:
    stored = get_setting("preferences", {})
    prefs = dict(DEFAULT_PREFERENCES)
    if isinstance(stored, dict):
        for key in prefs:
            if key in stored:
                prefs[key] = stored[key]
    return prefs


def save_preferences(updates: dict) -> dict:
    prefs = get_preferences()
    for key in DEFAULT_PREFERENCES:
        if key in updates:
            prefs[key] = updates[key]
    set_setting("preferences", prefs)
    return prefs


def get_project_setting(project_id: int, name: str, default=None):
    return get_setting(f"{name}:{int(project_id)}", default)


def set_project_setting(project_id: int, name: str, value) -> None:
    set_setting(f"{name}:{int(project_id)}", value)

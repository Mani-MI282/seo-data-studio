import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from io import StringIO

import pandas as pd

from services.paths import DATA_DIR as DATA

DB_PATH = DATA / "studio.sqlite3"


@contextmanager
def conn():
    """Yield a connection that is committed on success and always closed.

    sqlite3's own context manager only commits; it does not close the handle.
    """
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        # WAL lets the Streamlit and API containers read while one of them writes.
        c.execute("PRAGMA journal_mode=WAL")
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()


def now():
    return datetime.now().isoformat(timespec="seconds")


def init():
    with conn() as c:
        c.executescript(
            """CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,domain TEXT,client TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,kind TEXT,created TEXT,rows TEXT,filename TEXT);
            CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),kind TEXT,payload TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS mappings(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,payload TEXT);
            CREATE INDEX IF NOT EXISTS idx_snapshots_project ON snapshots(project);
            CREATE INDEX IF NOT EXISTS idx_records_project_kind ON records(project, kind);"""
        )
        _migrate(c)


def query(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def execute(sql, args=()):
    with conn() as c:
        return c.execute(sql, args).lastrowid


DEMO_PROJECT_NAME = "[DEMO] پروژه نمونه"


def _migrate(c):
    """Add snapshots.digest to databases created before it existed, then backfill it
    from the legacy 'name#sha256:HEX' marker in filename. Runs only when the column is new."""
    cols = {r["name"] for r in c.execute("PRAGMA table_info(snapshots)").fetchall()}
    if "digest" not in cols:
        c.execute("ALTER TABLE snapshots ADD COLUMN digest TEXT")
        c.execute(
            "UPDATE snapshots SET digest = substr(filename, instr(filename, '#sha256:') + 8) "
            "WHERE digest IS NULL AND instr(filename, '#sha256:') > 0"
        )
    c.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_digest ON snapshots(project, digest)")
    # Project profile columns (phase 2). Added only when missing, so old databases upgrade in place.
    pcols = {r["name"] for r in c.execute("PRAGMA table_info(projects)").fetchall()}
    for col, ddl in (
        ("site_type", "TEXT DEFAULT ''"),
        ("language", "TEXT DEFAULT 'fa'"),
        ("exclude_patterns", "TEXT DEFAULT ''"),
        ("archived", "INTEGER DEFAULT 0"),
    ):
        if col not in pcols:
            c.execute(f"ALTER TABLE projects ADD COLUMN {col} {ddl}")


def save_snapshot(p, name, kind, df, filename, digest=None):
    if digest is None and "#sha256:" in (filename or ""):
        digest = filename.split("#sha256:", 1)[1] or None
    return execute(
        "INSERT INTO snapshots(project,name,kind,created,rows,filename,digest) VALUES(?,?,?,?,?,?,?)",
        (p, name, kind, now(), df.to_json(orient="table", force_ascii=False, date_format="iso"), filename, digest),
    )


def get_or_create_demo_project():
    """Demo data goes into its own project so real projects never contain fake rows."""
    rows = query("SELECT id FROM projects WHERE name=? ORDER BY id LIMIT 1", (DEMO_PROJECT_NAME,))
    if rows:
        return rows[0]["id"]
    return execute(
        "INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)",
        (DEMO_PROJECT_NAME, "demo.invalid", "Demo", now()),
    )


def load_snapshot(id):
    rows = query("SELECT * FROM snapshots WHERE id=?", (id,))
    if not rows:
        raise ValueError(f"Snapshot #{id} پیدا نشد")
    return pd.read_json(StringIO(rows[0]["rows"]), orient="table")


def add_record(p, kind, payload):
    return execute(
        "INSERT INTO records(project,kind,payload,created) VALUES(?,?,?,?)",
        (p, kind, json.dumps(payload, ensure_ascii=False), now()),
    )


def delete_record(p, kind, rid):
    """Delete one record, only if it belongs to this project and kind."""
    with conn() as c:
        c.execute("DELETE FROM records WHERE id=? AND project=? AND kind=?", (rid, p, kind))


def records(p, kind):
    return [
        dict(id=r["id"], created=r["created"], **json.loads(r["payload"]))
        for r in query("SELECT * FROM records WHERE project=? AND kind=? ORDER BY id DESC", (p, kind))
    ]

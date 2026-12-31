"""Phase 10: project backup ZIP and a restore test in a temporary database.

The live database is never touched: DB_PATH and DATA are patched to a tmp directory.
"""

import io
import json
import zipfile

import pandas as pd
import pytest

from services import backup, db, project_notes, projects


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "studio.sqlite3")
    db.init()
    return tmp_path


def _seed(name="پروژه اصلی"):
    pid = projects.create_project(name, domain="shop.test")
    crawl = pd.DataFrame(
        {"url": ["https://shop.test/", "https://shop.test/x"], "status": [200, 404], "title": ["خانه", ""]}
    )
    db.save_snapshot(pid, "خزش ۱", "crawl", crawl, "crawl.csv")
    db.add_record(pid, "task", {"title": "رفع ۴۰۴", "url": "https://shop.test/x", "rule_key": "http_error"})
    project_notes.add_note(pid, "یادداشت مهم", "seo, shop")
    return pid


def test_zip_contains_manifest_snapshot_json_and_csv(tmp_db):
    pid = _seed()
    blob = backup.export_project(pid)
    names = zipfile.ZipFile(io.BytesIO(blob)).namelist()
    assert "project.json" in names
    assert "snapshots/0000.json" in names and "snapshots/0000.csv" in names


def test_restore_into_temporary_database_recovers_snapshot_and_records(tmp_db, tmp_path, monkeypatch):
    src_pid = _seed()
    blob = backup.export_project(src_pid)
    original = db.load_snapshot(db.query("SELECT id FROM snapshots WHERE project=?", (src_pid,))[0]["id"])

    # A fresh, empty database in another directory: this is the restore target.
    other = tmp_path / "restored"
    other.mkdir()
    monkeypatch.setattr(db, "DATA", other)
    monkeypatch.setattr(db, "DB_PATH", other / "studio.sqlite3")
    db.init()

    new_pid = backup.restore_project(blob)
    assert db.query("SELECT COUNT(*) AS n FROM projects WHERE id=?", (new_pid,))[0]["n"] == 1
    restored_proj = db.query("SELECT * FROM projects WHERE id=?", (new_pid,))[0]
    assert restored_proj["name"].endswith("(بازیابی)")
    assert restored_proj["domain"] == "shop.test"

    snap = db.query("SELECT * FROM snapshots WHERE project=?", (new_pid,))
    assert len(snap) == 1
    restored = db.load_snapshot(snap[0]["id"])
    pd.testing.assert_frame_equal(restored.reset_index(drop=True), original.reset_index(drop=True))

    assert db.records(new_pid, "task")[0]["rule_key"] == "http_error"
    assert project_notes.all_tags(new_pid) == ["seo", "shop"]


def test_restore_does_not_touch_the_original_project(tmp_db):
    src = _seed()
    blob = backup.export_project(src)
    backup.restore_project(blob)
    assert len(db.query("SELECT * FROM projects")) == 2
    assert len(db.query("SELECT * FROM snapshots WHERE project=?", (src,))) == 1


def test_non_zip_file_is_rejected_without_writes(tmp_db):
    with pytest.raises(backup.BackupError):
        backup.restore_project(b"not a zip")
    assert db.query("SELECT COUNT(*) AS n FROM projects")[0]["n"] == 0


def test_zip_without_project_json_is_rejected(tmp_db):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("other.txt", "x")
    with pytest.raises(backup.BackupError):
        backup.restore_project(buf.getvalue())
    assert db.query("SELECT COUNT(*) AS n FROM projects")[0]["n"] == 0


def test_wrong_format_or_newer_version_is_rejected(tmp_db):
    for manifest in ({"format": "other", "version": 1}, {"format": backup.FORMAT, "version": 99}):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("project.json", json.dumps(manifest))
        with pytest.raises(backup.BackupError):
            backup.restore_project(buf.getvalue())
    assert db.query("SELECT COUNT(*) AS n FROM projects")[0]["n"] == 0


def test_missing_snapshot_file_is_rejected_before_writing(tmp_db):
    pid = _seed()
    blob = backup.export_project(pid)
    src = zipfile.ZipFile(io.BytesIO(blob))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as dst:
        for n in src.namelist():
            if n.startswith("snapshots/0000.json"):
                continue
            dst.writestr(n, src.read(n))
    before = db.query("SELECT COUNT(*) AS n FROM projects")[0]["n"]
    with pytest.raises(backup.BackupError):
        backup.restore_project(buf.getvalue())
    assert db.query("SELECT COUNT(*) AS n FROM projects")[0]["n"] == before

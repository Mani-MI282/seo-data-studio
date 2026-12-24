from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

import db
from services import insights, search
from ui import components, icons, navigation, theme
from ui.pages import dashboard

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def temp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA", tmp_path)
    db.init()
    return tmp_path


def _legacy_db(path: Path) -> None:
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,domain TEXT,client TEXT,created TEXT);
        CREATE TABLE snapshots(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,kind TEXT,created TEXT,rows TEXT,filename TEXT);
        CREATE TABLE records(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),kind TEXT,payload TEXT,created TEXT);
        CREATE TABLE mappings(id INTEGER PRIMARY KEY,project INTEGER REFERENCES projects(id),name TEXT,payload TEXT);
        INSERT INTO projects(id,name,domain,client,created) VALUES(1,'قدیمی','old.example','کارفرما','2025-01-01T10:00:00');
        INSERT INTO snapshots(id,project,name,kind,created,rows,filename) VALUES(1,1,'داده قدیمی','gsc','2025-01-02T10:00:00','{"schema":{},"data":[]}','old.csv');
        INSERT INTO records(id,project,kind,payload,created) VALUES(1,1,'task','{"title":"وظیفه قدیمی"}','2025-01-03T10:00:00');
        """
    )
    con.commit()
    con.close()


def test_migration_preserves_legacy_data_and_creates_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA", tmp_path)
    _legacy_db(tmp_path / "studio.sqlite3")

    db.init()

    assert db.applied_migrations() == [1, 2]
    assert db.query("SELECT name FROM projects WHERE id=1")[0]["name"] == "قدیمی"
    assert db.query("SELECT name FROM snapshots WHERE id=1")[0]["name"] == "داده قدیمی"
    assert db.records(1, "task")[0]["title"] == "وظیفه قدیمی"
    tables = {row["name"] for row in db.query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"app_settings", "schema_migrations"} <= tables

    backups = db.list_backups()
    assert len(backups) == 1
    assert "pre-migration-v1" in backups[0]["reason"]
    backup_path = Path(backups[0]["path"])
    assert backup_path.exists()
    with sqlite3.connect(backup_path) as backup:
        assert backup.execute("SELECT name FROM projects WHERE id=1").fetchone()[0] == "قدیمی"

    # Re-running init must be idempotent and must not create another backup.
    db.init()
    assert len(db.list_backups()) == 1


def test_fresh_database_has_no_backup(temp_data):
    assert db.applied_migrations() == [1, 2]
    assert db.list_backups() == []


def test_preferences_and_project_settings_roundtrip(temp_data):
    prefs = db.get_preferences()
    assert prefs["theme"] == "system"
    assert prefs["sidebar_collapsed"] is False
    assert prefs["hidden_pages"] == []

    db.save_preferences({"theme": "dark", "accent": "#7C3AED", "font_size": "large", "compact_tables": True, "sidebar_collapsed": True, "hidden_pages": ["simulator"], "default_page": "analysis"})
    updated = db.get_preferences()
    assert updated["theme"] == "dark"
    assert updated["accent"] == "#7C3AED"
    assert updated["compact_tables"] is True
    assert updated["hidden_pages"] == ["simulator"]

    db.set_project_setting(7, "dashboard_layout", ["trend", "summary"])
    assert db.get_project_setting(7, "dashboard_layout") == ["trend", "summary"]
    assert db.get_project_setting(8, "dashboard_layout", ["default"]) == ["default"]


def test_dashboard_metrics_use_real_data(temp_data):
    project_id = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("فروشگاه", "shop.example", "", db.now()))
    broken = pd.DataFrame(
        {
            "broken": ["https://shop.example/old", "https://shop.example/old2"],
            "source": ["https://shop.example/a", "https://shop.example/b"],
            "anchor": ["خرید", "محصول"],
        }
    )
    db.save_snapshot(project_id, "لینک‌های خراب", "broken", broken, "broken.csv")
    crawl = pd.DataFrame(
        {
            "url": ["https://shop.example/a", "https://shop.example/b"],
            "status": [200, 404],
            "title": ["", "محصول"],
            "meta": ["توضیح", "توضیح"],
            "h1": ["عنوان", "عنوان"],
        }
    )
    db.save_snapshot(project_id, "خزش سایت", "crawl", crawl, "crawl.csv")
    db.add_record(project_id, "task", {"title": "وظیفه باز", "status": "جدید", "due": str((datetime.now() - timedelta(days=1)).date())})
    db.add_record(project_id, "task", {"title": "وظیفه انجام‌شده", "status": "انجام‌شده"})

    metrics = insights.dashboard_metrics(project_id)
    assert metrics["snapshot_count"] == 2
    assert metrics["latest"]["kind"] == "crawl"
    assert metrics["issues_total"] >= 2
    assert metrics["issues_high"] >= 1
    assert metrics["broken_count"] == 2
    assert metrics["open_tasks"] == 1
    assert metrics["tasks_total"] == 2
    assert metrics["kind_counts"] == {"broken": 1, "crawl": 1}

    groups = insights.priority_groups(metrics["issues_df"])
    assert groups and groups[0]["count"] >= 1
    assert {group["tone"] for group in groups} <= {"danger", "warning", "info"}

    trend = insights.trend_series(project_id)
    assert len(trend) == 2
    assert all("total" in point and "high" in point for point in trend)

    activity = insights.recent_activity(project_id)
    assert any(item["kind"] == "snapshot" for item in activity)
    assert any(item["kind"] == "task" for item in activity)

    notes = insights.notifications(project_id)
    assert any("داده جدید" in item["title"] for item in notes)
    assert any("عقب‌افتاده" in item["title"] for item in notes)


def test_dashboard_layout_is_persisted_per_project(temp_data):
    project_id = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("پروژه", "p.example", "", db.now()))
    assert dashboard.get_layout(project_id) == dashboard.DEFAULT_LAYOUT
    dashboard.save_layout(project_id, ["trend", "summary"])
    assert dashboard.get_layout(project_id) == ["trend", "summary"]
    dashboard.save_layout(project_id, ["trend", "trend", "invalid"])
    assert dashboard.get_layout(project_id) == dashboard.DEFAULT_LAYOUT
    dashboard.save_layout(project_id, [])
    assert dashboard.get_layout(project_id) == []


def test_global_search_across_projects_and_rows(temp_data):
    p1 = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("فروشگاه سنگ", "stone.example", "", db.now()))
    p2 = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("پروژه دوم", "second.example", "", db.now()))
    frame = pd.DataFrame({"url": ["https://stone.example/marble", "https://stone.example/granite"], "query": ["سنگ مرمر", "سنگ گرانیت"], "clicks": [10, 5], "impressions": [1000, 500], "position": [4, 8]})
    db.save_snapshot(p1, "GSC مرمر", "gsc", frame, "gsc.csv")
    db.add_record(p1, "task", {"title": "اصلاح عنوان سنگ مرمر", "status": "جدید", "url": "https://stone.example/marble"})
    db.add_record(p2, "task", {"title": "بررسی سنگ مرمر در پروژه دوم", "status": "جدید"})

    result = search.global_search(p1, "مرمر", all_projects=False)
    assert any(row["url"] == "https://stone.example/marble" for row in result["rows"])
    assert any(record["project"] == p1 for record in result["records"])
    assert all(record["project"] == p1 for record in result["records"])
    assert any("سنگ مرمر" in row["label"] for row in result["rows"])

    all_result = search.global_search(p1, "مرمر", all_projects=True)
    assert {record["project"] for record in all_result["records"]} == {p1, p2}

    assert search.total_results(search.global_search(p1, "a")) >= 0
    assert search.total_results(search.global_search(p1, "x")) == 0


def test_ui_helpers_and_theme():
    svg = icons.icon("search")
    assert "<svg" in svg and 'stroke="currentColor"' in svg
    assert "<svg" in icons.icon("not-a-real-icon")

    dark = theme.build_css({"theme": "dark", "accent": "#2563EB", "sidebar_collapsed": True})
    assert "--sds-bg: #0B1220" in dark
    assert "--sds-sidebar-width: 78px" in dark
    assert "Vazirmatn" in dark
    system = theme.build_css({"theme": "system"})
    assert "prefers-color-scheme: dark" in system
    light = theme.build_css({"theme": "light"})
    assert "--sds-bg: #F5F7FB" in light

    assert "page=analysis" in navigation.nav_url("analysis", 3, False, snapshot=9)
    assert "sidebar=1" in navigation.nav_url("analysis", 3, True)
    assert navigation.next_theme("light") == "dark"
    assert navigation.next_theme("dark") == "system"
    assert navigation.next_theme("system") == "light"
    visible = navigation.visible_groups(["simulator"])
    assert all(item["key"] != "simulator" for group in visible for item in group["items"])
    assert components.esc("<script>") == "&lt;script&gt;"
    assert components._is_url_column("url") and not components._is_url_column("title")
    assert components._badge_tone("status", "404") == "warning"
    assert components._badge_tone("status", "500") == "danger"
    assert components._badge_tone("priority", "بالا") == "danger"
    assert components._badge_tone("state", "جدید") == "info"


def test_streamlit_app_smoke(temp_data, monkeypatch):
    from streamlit.testing.v1 import AppTest

    app_path = str(ROOT / "app.py")
    at = AppTest.from_file(app_path, default_timeout=30).run()
    assert not at.exception

    project_id = db.execute("INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)", ("پروژه تست", "test.example", "", db.now()))
    frame = pd.DataFrame({"url": ["https://test.example/a", "https://test.example/b"], "status": [200, 404], "title": ["صفحه", ""], "meta": ["توضیح", "توضیح"], "h1": ["عنوان", "عنوان"]})
    db.save_snapshot(project_id, "خزش تست", "crawl", frame, "crawl.csv")

    at = AppTest.from_file(app_path, default_timeout=30).run()
    assert not at.exception

    for page in ("dashboard", "projects", "ingest", "crawler", "analysis", "url_profile", "compare", "simulator", "rules", "tasks", "reports", "backup", "history", "settings", "brief", "experiments", "knowledge"):
        at = AppTest.from_file(app_path, default_timeout=30)
        at.query_params["page"] = page
        at.query_params["project"] = str(project_id)
        at.run()
        assert not at.exception, f"page {page} raised: {at.exception}"

"""Phase 10: Persian Word report from the latest crawl."""

import io

import pandas as pd
import pytest
from docx import Document

from services import db, latest_report, projects


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "studio.sqlite3")
    db.init()


def _text(blob):
    return "\n".join(p.text for p in Document(io.BytesIO(blob)).paragraphs)


def test_no_crawl_gives_a_clear_error(tmp_db):
    pid = projects.create_project("بدون خزش")
    with pytest.raises(ValueError):
        latest_report.build_latest_report(pid)


def test_report_uses_the_latest_crawl_not_the_first(tmp_db):
    pid = projects.create_project("گزارش", domain="s.test")
    old = pd.DataFrame({"url": ["https://s.test/a"], "status": [200], "title": ["A"]})
    new = pd.DataFrame(
        {"url": [f"https://s.test/{i}" for i in range(3)], "status": [404, 200, 404], "title": ["", "B", "C"]}
    )
    db.save_snapshot(pid, "قدیمی", "crawl", old, "old.csv")
    db.save_snapshot(pid, "جدید", "crawl", new, "new.csv")
    db.add_record(pid, "task", {"title": "رفع ۴۰۴", "url": "https://s.test/0", "priority": "بالا", "status": "جدید"})

    text = _text(latest_report.build_latest_report(pid))
    assert "گزارش کوتاه سئو" in text
    assert "تعداد URL: 3" in text
    assert "خطاهای 4xx: 2" in text
    assert "تسک باز: 1" in text
    assert "جدید" in text


def test_non_crawl_snapshot_is_not_used_as_the_latest_crawl(tmp_db):
    pid = projects.create_project("مخلوط")
    db.save_snapshot(pid, "کرال", "crawl", pd.DataFrame({"url": ["u"], "status": [200]}), "c.csv")
    db.save_snapshot(pid, "بک‌لینک", "backlinks", pd.DataFrame({"x": [1]}), "b.csv")
    assert latest_report.latest_crawl(pid)["name"] == "کرال"

"""Phase 12: RAG chunks written to data/rag/<project_id>/chunks.jsonl after a crawl, with no OpenAI key;
metrics-only dashboard numbers."""

import json

import pandas as pd
import pytest

from services import db, post_crawl, projects
from services.rag import rag_export


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "studio.sqlite3")
    db.init()
    return tmp_path


def test_rag_dir_is_data_rag_project_id(tmp_path):
    assert rag_export.rag_dir(tmp_path, 7) == tmp_path / "rag" / "7"


def test_post_crawl_writes_chunks_jsonl_without_any_openai_key(tmp_db, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    pid = projects.create_project("RAG", domain="r.test")
    pages = [
        {"url": "https://r.test/", "status": 200, "title": "خانه", "word_count": 300},
        {"url": "https://r.test/x", "status": 404, "title": "", "word_count": 0},
    ]
    result = post_crawl.run_post_crawl(pid, pages, stats={}, job_id="t1")
    jl = tmp_db / "rag" / str(pid) / "chunks.jsonl"
    assert jl.exists(), result
    rows = [json.loads(line) for line in jl.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert rows and all(r["project_id"] == pid for r in rows)
    # The package must not be written under the old exports path any more.
    assert not (tmp_db / "exports" / f"project_{pid}" / "chunks.jsonl").exists()


def test_dashboard_metrics_come_from_the_database(tmp_db):
    import domain.dashboard as dash

    pid = projects.create_project("داشبورد", domain="d.test")
    assert dash.metrics(pid)["urls"] is None  # no crawl yet: honest, not zero
    pages = pd.DataFrame({"url": ["a", "b", "c"], "status": [200, 404, 500], "title": ["x", "y", "z"]})
    db.save_snapshot(pid, "خزش", "crawl", pages, "c.csv")
    db.add_record(pid, "task", {"title": "t1", "status": "جدید"})
    db.add_record(pid, "task", {"title": "t2", "status": "بسته"})
    m = dash.metrics(pid)
    assert m["urls"] == 3
    assert m["http_4xx"] == 1
    assert m["open_tasks"] == 1
    assert m["last_crawl"] is not None
    assert set(m) == {"urls", "http_4xx", "open_tasks", "last_crawl"}  # metrics only

"""Phase 4: a crawl job reports real stages (queue, fetch, parse, save, done) in its JSON file.

No network: the HTTP fetch is replaced with a scripted fake, and job threads are not started.
"""

import pytest

from crawler import engine, worker
from crawler.engine import CrawlConfig, CrawlResult

HTML = "<html><head><title>صفحه</title></head><body><h1>سلام</h1></body></html>"


def _fake_fetch(session, url, timeout, render_js):
    meta = {"redirect_hops": 0, "headers_captured": 1, "hdr_hsts": "", "hdr_csp": "", "hdr_xcto": "", "retry_after": ""}
    return 200, url, HTML, "text/html", 1.0, meta


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    monkeypatch.setattr(engine, "assert_public_url", lambda u: ("example.test", 443, "203.0.113.10"))
    monkeypatch.setattr(engine, "_fetch_html", _fake_fetch)


def test_engine_reports_fetch_then_parse_for_every_page():
    stages = []
    cfg = CrawlConfig(
        start_url="https://example.test/",
        max_pages=2,
        max_depth=1,
        delay_seconds=0,
        respect_robots=False,
        use_sitemap=False,
    )
    # Make the crawl visit exactly two pages: start page links to /b.
    original = engine._extract_page

    def extract_with_link(url, *args, **kwargs):
        page, links, images, discovered = original(url, *args, **kwargs)
        return page, links, images, ["https://example.test/b"] if url.endswith("/") else []

    engine._extract_page = extract_with_link
    try:
        result = engine.run_crawl(cfg, on_stage=stages.append)
    finally:
        engine._extract_page = original

    assert len(result.pages) == 2
    assert stages == ["fetch", "parse", "fetch", "parse"]


def test_engine_without_callback_still_works():
    cfg = CrawlConfig(
        start_url="https://example.test/",
        max_pages=1,
        max_depth=0,
        delay_seconds=0,
        respect_robots=False,
        use_sitemap=False,
    )
    assert len(engine.run_crawl(cfg).pages) == 1


def test_queued_job_file_says_queue(monkeypatch):
    class _NoThread:
        def __init__(self, *a, **k):
            pass

        def start(self):
            pass

    monkeypatch.setattr(worker, "_redis_client", lambda: None)
    monkeypatch.setattr(worker.threading, "Thread", _NoThread)
    job_id = worker.start_job(1, {"start_url": "https://example.test/"})
    assert worker.get_job(job_id)["stage"] == "queue"


def test_running_job_passes_through_fetch_parse_save_and_done(monkeypatch):
    seen = []
    original_write = worker._write

    def record(job_id, payload):
        seen.append(payload.get("stage"))
        original_write(job_id, payload)

    def fake_run_crawl(cfg, on_progress=None, should_stop=None, on_stage=None):
        on_stage("fetch")
        on_stage("parse")
        return CrawlResult(pages=[{"url": "https://example.test/", "status": 200, "depth": 0}])

    monkeypatch.setattr(worker, "_write", record)
    monkeypatch.setattr(worker, "run_crawl", fake_run_crawl)
    monkeypatch.setattr(worker, "_redis_client", lambda: None)
    import services.notifications as notifications
    import services.post_crawl as post_crawl

    monkeypatch.setattr(notifications, "add", lambda *a, **k: None)
    monkeypatch.setattr(post_crawl, "run_post_crawl", lambda *a, **k: {})

    job = {
        "id": "stagetest01",
        "project_id": 1,
        "status": "queued",
        "stage": "queue",
        "config": {"start_url": "https://example.test/"},
        "patterns": [],
        "created": "2026-01-01T00:00:00",
        "progress": {},
        "events": [],
        "cancel": False,
    }
    original_write(job["id"], job)
    worker._run(job["id"])

    final = worker.get_job(job["id"])
    assert final["status"] == "completed"
    assert final["stage"] == "done"
    order = [s for s in seen if s]
    for expected in ("fetch", "parse", "save", "done"):
        assert expected in order
    assert order.index("fetch") < order.index("parse") < order.index("save") < order.index("done")

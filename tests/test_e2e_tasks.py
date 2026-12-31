"""End-to-end acceptance: crawl a 5-page local site (one 404, one empty title), then create tasks.

Loopback is allowed only inside this test by monkeypatching the SSRF guard, the same way
test_e2e_onpage.py does. Nothing leaves the machine.
"""

import http.server
import sys
import threading
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crawler.engine as engine  # noqa: E402
from domain import filters_tasks  # noqa: E402
from services import db, projects  # noqa: E402

PAGES = {
    "/": '<html><head><title>خانه سایت</title><meta name="description" content="توضیح">'
    '</head><body><h1>خانه</h1><a href="/p1">1</a><a href="/p2">2</a>'
    '<a href="/p3">3</a><a href="/p4">4</a></body></html>',
    "/p1": '<html><head><title>صفحه یک</title></head><body><h1>یک</h1><a href="/">خانه</a></body></html>',
    "/p3": '<html><head></head><body><h1>بدون عنوان</h1><a href="/">خانه</a></body></html>',  # title is empty
    "/p4": '<html><head><title>صفحه چهار</title></head><body><h1>چهار</h1><a href="/">خانه</a></body></html>',
}  # /p2 is intentionally missing -> 404


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        body = PAGES.get(path)
        self.send_response(200 if body is not None else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or "").encode("utf-8"))

    def log_message(self, *a):
        pass


@pytest.fixture
def site(monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(engine, "assert_public_url", lambda url: ("127.0.0.1", port, "127.0.0.1"))
    yield port
    server.shutdown()


def _crawl(port, progress):
    cfg = engine.CrawlConfig(
        start_url=f"http://127.0.0.1:{port}/",
        max_pages=5,
        max_depth=2,
        delay_seconds=0,
        timeout=5,
        respect_robots=False,
        use_sitemap=False,
    )
    return engine.run_crawl(cfg, on_progress=progress)


def test_five_page_crawl_reports_live_progress_and_creates_tasks_once(site):
    db.init()
    pid = projects.create_project("تست پایانی خزش")

    progress_updates = []
    result = _crawl(site, progress_updates.append)

    assert len(result.pages) == 5
    assert progress_updates, "the crawler must report progress while it runs"
    assert progress_updates[-1]["done"] == 5
    assert [u["done"] for u in progress_updates] == sorted(u["done"] for u in progress_updates)

    df = pd.DataFrame(result.pages)
    by_path = {p.rsplit("/", 1)[-1] or "/": p for p in df["url"]}
    assert int(df.loc[df["url"] == by_path["p2"], "status"].iloc[0]) == 404

    created_404 = filters_tasks.create_tasks_from_filter(pid, df, "http_4xx", db.add_record, [])
    created_title = filters_tasks.create_tasks_from_filter(pid, df, "missing_title", db.add_record, [])
    assert created_404 >= 1 and created_title >= 1

    tasks = db.records(pid, "task")
    urls_404 = {t["url"] for t in tasks if t["title"].startswith("خطای HTTP")}
    urls_title = {t["url"] for t in tasks if t["title"].startswith("بدون Title")}
    assert by_path["p2"] in urls_404
    assert by_path["p3"] in urls_title

    # Running the same rules again must not duplicate tasks for the same URL and rule.
    again = filters_tasks.create_tasks_from_filter(pid, df, "http_4xx", db.add_record, db.records(pid, "task"))
    assert again == 0
    assert len(db.records(pid, "task")) == len(tasks)

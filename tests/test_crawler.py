import sys
import http.server
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crawler.engine as engine  # noqa: E402
from crawler.engine import CrawlConfig, run_crawl, _normalize_url  # noqa: E402

PAGES = {
    "/": "<html><head><title>Home Test</title></head><body><a href='/about'>about</a></body></html>",
    "/about": "<html><head><title>About Test</title></head><body>About</body></html>",
}


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGES.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep test output quiet
        pass


@pytest.fixture
def local_site(monkeypatch):
    """Serve a tiny site on 127.0.0.1 so the test never needs the internet."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # The SSRF guard correctly refuses loopback addresses. This test covers the
    # crawler itself, so the guard is relaxed here only. test_hardening.py covers the guard.
    def allow_local(url):
        from urllib.parse import urlsplit

        parts = urlsplit(url)
        return parts.hostname, parts.port or 80, "127.0.0.1"

    monkeypatch.setattr(engine, "assert_public_url", allow_local)
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()
        server.server_close()


def test_normalize():
    assert _normalize_url("https://Ex.com/a/#x").startswith("https://ex.com")


def test_crawl_local_site(local_site):
    r = run_crawl(
        CrawlConfig(
            start_url=local_site,
            max_pages=2,
            max_depth=1,
            delay_seconds=0.0,
            use_sitemap=False,
            respect_robots=False,
        )
    )
    assert r.stats["pages"] == 2
    titles = {p.get("title") for p in r.pages}
    assert {"Home Test", "About Test"} <= titles

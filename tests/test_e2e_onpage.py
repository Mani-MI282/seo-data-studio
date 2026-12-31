"""End-to-end: crawl a small local site with known problems, then run the on-page checks.

The crawler's SSRF guard blocks loopback, so the test replaces assert_public_url with one
that allows 127.0.0.1 (the same approach as test_crawler.py). Nothing leaves the machine.
"""

import http.server
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import crawler.engine as engine  # noqa: E402
from domain.onpage_checks import analyze_onpage  # noqa: E402

LONG = "T" * 55
META = "M" * 130


def _html(title, meta, body, head=""):
    m = f'<meta name="description" content="{meta}">' if meta else ""
    return f"<!doctype html><html><head><title>{title}</title>{m}{head}</head><body>{body}</body></html>"


def _site():
    return {
        "/": (
            200,
            _html(
                LONG,
                META,
                '<a href="/a">a</a> <a href="/b">b</a> <a href="/old">old</a>',
                '<meta property="og:title" content="x"><meta name="twitter:card" content="s">',
            ),
        ),
        "/a": (
            200,
            _html(
                "Short",
                "",
                '<h1>One</h1><h1>Two</h1><img src="/x.png"><a href="/b">b</a>',
                '<link rel="canonical" href="/other">',
            ),
        ),
        "/b": (
            200,
            _html(
                LONG,
                META,
                '<a href="/a">a</a>',
                '<meta property="og:title" content="b"><meta name="twitter:card" content="s">',
            ),
        ),
        "/orphan": (200, _html(LONG, META, "<h1>Only the sitemap knows me</h1>")),
        "/other": (200, _html(LONG, META, "<h1>Other</h1>")),
        "/robots.txt": (404, ""),
        "/sitemap.xml": (
            200,
            '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            "<url><loc>http://SITEHOST/orphan</loc></url></urlset>",
        ),
    }


class _Handler(http.server.BaseHTTPRequestHandler):
    routes: dict = {}
    redirects = {"/old": "/new1", "/new1": "/new2"}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in self.redirects:
            self.send_response(301 if path == "/old" else 302)
            self.send_header("Location", self.redirects[path])
            self.end_headers()
            return
        if path == "/new2":
            body = _html(LONG, META, "<h1>New</h1>").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/sitemap.xml":
            host = self.headers.get("Host", "127.0.0.1")
            body = self.routes["/sitemap.xml"][1].replace("SITEHOST", host).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.end_headers()
            self.wfile.write(body)
            return
        code, body = self.routes.get(path, (404, ""))
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *a):
        pass


def _crawl_site(monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    _Handler.routes = _site()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(engine, "assert_public_url", lambda url: ("127.0.0.1", port, "127.0.0.1"))
    try:
        cfg = engine.CrawlConfig(
            start_url=f"http://127.0.0.1:{port}/",
            max_pages=20,
            max_depth=4,
            delay_seconds=0,
            timeout=5,
            respect_robots=False,
            use_sitemap=True,
        )
        result = engine.run_crawl(cfg)
    finally:
        server.shutdown()
    return result


def _path(url):
    from urllib.parse import urlsplit

    return urlsplit(url).path or "/"


def test_crawl_then_checks_find_the_known_problems(monkeypatch):
    result = _crawl_site(monkeypatch)
    pages = pd.DataFrame(result.pages)
    links = pd.DataFrame(result.links)
    checks = {c["code"]: c for c in analyze_onpage(pages, links)["checks"]}

    def paths(code):
        return sorted(_path(u) for u in checks[code]["urls"])

    # Crawled set: home, the two linked pages, the redirecting URL, and the sitemap-only page.
    # /new1 and /new2 are not recorded as pages: the redirect is recorded under /old.
    assert sorted(_path(u) for u in pages["url"]) == ["/", "/a", "/b", "/old", "/orphan"]
    assert paths("title_short") == ["/a"]
    assert paths("h1_multiple") == ["/a"]
    assert paths("images_no_alt") == ["/a"]
    assert paths("canonical_mismatch") == ["/a"]
    assert paths("redirect_chain") == ["/old"]
    assert paths("orphan_pages") == ["/orphan"]
    assert paths("og_missing") == ["/a", "/old", "/orphan"]  # /old serves /new2, which has no OG tags
    assert paths("breadcrumb_missing") == []  # no page here is deeper than one segment
    assert checks["hsts_missing"]["status"] == "ok"  # plain http: HSTS is not required

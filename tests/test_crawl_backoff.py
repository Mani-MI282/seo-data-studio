"""Phase 4: 429 / Retry-After handling in the HTTP crawler (no network, no real sleeping)."""

import email.utils

import pytest

from crawler import engine
from crawler.engine import CrawlConfig, parse_retry_after


@pytest.mark.parametrize(
    "value,expected",
    [
        ("5", 5.0),
        ("0", 0.0),
        ("  12  ", 12.0),
        ("9999", engine.MAX_RETRY_WAIT),  # clamped
        ("-3", 0.0),  # negative is "now"
        ("", None),
        (None, None),
        ("soon", None),
        ("nan", None),
        ("inf", None),
    ],
)
def test_parse_retry_after_delta_seconds(value, expected):
    assert parse_retry_after(value) == expected


def test_parse_retry_after_http_date_is_relative_to_now():
    now = 1_800_000_000.0
    when = email.utils.formatdate(now + 30, usegmt=True)
    assert parse_retry_after(when, now=now) == pytest.approx(30.0, abs=1.0)


def test_parse_retry_after_past_http_date_means_retry_now():
    now = 1_800_000_000.0
    past = email.utils.formatdate(now - 500, usegmt=True)
    assert parse_retry_after(past, now=now) == 0.0


def _scripted_fetch(responses):
    """Return a fake _fetch_html that replays (status, retry_after_header, html) tuples."""
    calls = []

    def fake(session, url, timeout, render_js):
        calls.append(url)
        status, retry_after, html = responses[min(len(calls), len(responses)) - 1]
        meta = {
            "redirect_hops": 0,
            "headers_captured": 1,
            "hdr_hsts": "",
            "hdr_csp": "",
            "hdr_xcto": "",
            "retry_after": retry_after,
        }
        return status, url, html, "text/html", 1.0, meta

    return fake, calls


@pytest.fixture
def crawl_env(monkeypatch):
    waits = []
    monkeypatch.setattr(engine, "_wait", lambda s: waits.append(s))
    monkeypatch.setattr(engine, "assert_public_url", lambda u: ("example.test", 443, "203.0.113.10"))
    return waits


def _cfg():
    return CrawlConfig(
        start_url="https://example.test/",
        max_pages=5,
        max_depth=0,
        delay_seconds=0.0,
        respect_robots=False,
        use_sitemap=False,
    )


HTML = "<html><head><title>صفحه</title></head><body><h1>سلام</h1></body></html>"


def test_429_is_retried_once_after_retry_after_and_then_succeeds(monkeypatch, crawl_env):
    fake, calls = _scripted_fetch([(429, "7", ""), (200, "", HTML)])
    monkeypatch.setattr(engine, "_fetch_html", fake)

    result = engine.run_crawl(_cfg())

    assert crawl_env == [7.0]  # waited exactly as the server asked
    assert len(calls) == 2 and calls[0] == calls[1]  # same URL retried
    assert [p["status"] for p in result.pages] == [200]
    assert any("429" in e and "تلاش مجدد" in e for e in result.events)


def test_repeated_429_is_recorded_and_does_not_loop_forever(monkeypatch, crawl_env):
    fake, calls = _scripted_fetch([(429, "", "")])
    monkeypatch.setattr(engine, "_fetch_html", fake)

    result = engine.run_crawl(_cfg())

    assert len(calls) == 2  # one retry only
    assert [p["status"] for p in result.pages] == [429]
    assert len(crawl_env) == 2  # waited before the retry and again after the second 429
    assert all(w >= 3.0 for w in crawl_env)  # default backoff when no header


def test_huge_retry_after_is_capped(monkeypatch, crawl_env):
    fake, _ = _scripted_fetch([(429, "100000", ""), (200, "", HTML)])
    monkeypatch.setattr(engine, "_fetch_html", fake)

    engine.run_crawl(_cfg())

    assert crawl_env == [engine.MAX_RETRY_WAIT]


def test_no_429_means_no_waiting(monkeypatch, crawl_env):
    fake, _ = _scripted_fetch([(200, "", HTML)])
    monkeypatch.setattr(engine, "_fetch_html", fake)

    result = engine.run_crawl(_cfg())

    assert crawl_env == []
    assert [p["status"] for p in result.pages] == [200]

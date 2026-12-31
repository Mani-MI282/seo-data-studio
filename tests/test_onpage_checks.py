import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from crawler.engine import CrawlConfig, _extract_page
from domain.onpage_checks import META_MIN, TITLE_MIN, analyze_onpage


def _by_code(result):
    return {c["code"]: c for c in result["checks"]}


def test_empty_snapshot_has_no_checks():
    assert analyze_onpage(None) == {"checks": [], "pages": 0}
    assert analyze_onpage(pd.DataFrame())["checks"] == []


def test_title_length_bands_and_duplicates():
    good = "t" * TITLE_MIN  # exactly at the lower bound: not short
    df = pd.DataFrame({
        "url": ["https://x/a", "https://x/b", "https://x/c", "https://x/d"],
        "status": [200, 200, 200, 200],
        "title": ["short", good, good, "x" * 61],
        "meta": ["m" * 130] * 4,
        "h1_count": [1, 1, 1, 1],
        "images_no_alt": [0, 0, 0, 0],
    })
    checks = _by_code(analyze_onpage(df))
    assert checks["title_short"]["urls"] == ["https://x/a"]
    assert checks["title_long"]["urls"] == ["https://x/d"]
    # the two pages with the same long-enough title are duplicates
    assert set(checks["title_duplicate"]["urls"]) == {"https://x/b", "https://x/c"}


def test_meta_missing_short_long_and_duplicate():
    df = pd.DataFrame({
        "url": ["u1", "u2", "u3", "u4", "u5"],
        "status": [200] * 5,
        "title": ["t" * 55] * 5,
        "meta": ["", "s" * 50, "l" * 170, "d" * 130, "d" * 130],
    })
    checks = _by_code(analyze_onpage(df))
    assert checks["meta_missing"]["urls"] == ["u1"]
    assert checks["meta_short"]["urls"] == ["u2"]
    assert checks["meta_long"]["urls"] == ["u3"]
    assert set(checks["meta_duplicate"]["urls"]) == {"u4", "u5"}
    assert len("s" * 50) < META_MIN


def test_redirects_and_errors_are_not_checked():
    df = pd.DataFrame({
        "url": ["ok", "redir", "err"],
        "status": [200, 301, 404],
        "title": ["", "", ""],
        "meta": ["", "", ""],
    })
    result = analyze_onpage(df)
    assert result["pages"] == 1
    assert _by_code(result)["title_short"]["count"] == 0  # empty title is not "short"
    assert _by_code(result)["meta_missing"]["urls"] == ["ok"]


def test_missing_columns_are_not_evaluable_not_passing():
    df = pd.DataFrame({"url": ["a"], "status": [200], "title": ["t" * 55]})
    checks = _by_code(analyze_onpage(df))
    assert checks["meta_missing"]["status"] == "not_evaluable"
    assert checks["meta_missing"]["count"] is None
    assert checks["h1_multiple"]["status"] == "not_evaluable"
    assert checks["images_no_alt"]["status"] == "not_evaluable"
    assert checks["title_short"]["status"] == "ok"


def test_sample_is_capped_but_count_is_full():
    n = 35
    df = pd.DataFrame({
        "url": [f"https://x/{i}" for i in range(n)],
        "status": [200] * n,
        "title": ["t" * 55] * n,
        "meta": [""] * n,
    })
    c = _by_code(analyze_onpage(df))["meta_missing"]
    assert c["count"] == n
    assert len(c["urls"]) == 20


def test_h1_multiple_and_images_without_alt_detected():
    df = pd.DataFrame({
        "url": ["one", "two"],
        "status": [200, 200],
        "title": ["t" * 55, "t" * 55],
        "meta": ["m" * 130, "m" * 130],
        "h1_count": [1, 3],
        "images_no_alt": [0, 2],
    })
    checks = _by_code(analyze_onpage(df))
    assert checks["h1_multiple"]["urls"] == ["two"]
    assert checks["images_no_alt"]["urls"] == ["two"]
    assert checks["title_duplicate"]["count"] == 2


def test_extract_page_records_h1_count_and_images_without_alt():
    html = (
        "<html><head><title>T</title></head><body>"
        "<h1>A</h1><h1>B</h1>"
        "<img src='/a.png'><img src='/b.png' alt='ok'><img src='/c.png' alt='  '>"
        "</body></html>"
    )
    cfg = CrawlConfig(start_url="https://example.com/")
    page, _, _, _ = _extract_page(
        "https://example.com/", "https://example.com/", 200, 1.0, html, "text/html", cfg, "example.com"
    )
    assert page["h1_count"] == 2
    assert page["images"] == 3
    assert page["images_no_alt"] == 2


def test_canonical_mismatch_detected_and_self_canonical_ignored():
    df = pd.DataFrame({
        "url": ["https://x.com/a", "https://x.com/b/", "https://x.com/c", "https://x.com/d"],
        "final_url": ["https://x.com/a", "https://x.com/b", "https://x.com/c", "https://x.com/d"],
        "status": [200, 200, 200, 200],
        "title": ["t" * 55] * 4,
        "meta": ["m" * 130] * 4,
        "canonical": [
            "https://x.com/a/",            # same page, trailing slash -> not a mismatch
            "https://x.com/b#top",         # same page, fragment -> not a mismatch
            "https://x.com/other",         # points elsewhere -> mismatch
            "",                            # no canonical -> not a mismatch here
        ],
    })
    c = _by_code(analyze_onpage(df))["canonical_mismatch"]
    assert c["urls"] == ["https://x.com/c"]


def test_canonical_mismatch_not_evaluable_without_column():
    df = pd.DataFrame({"url": ["a"], "status": [200], "title": ["t" * 55], "meta": ["m" * 130]})
    assert _by_code(analyze_onpage(df))["canonical_mismatch"]["status"] == "not_evaluable"


def test_checks_table_is_persian_and_handles_not_evaluable():
    from domain.onpage_checks import checks_table

    df = pd.DataFrame({"url": ["a", "b"], "status": [200, 200], "title": ["t" * 55, ""], "meta": ["", ""]})
    rows = checks_table(analyze_onpage(df))
    by_name = {r["بررسی"]: r for r in rows}
    meta_row = next(r for r in rows if "meta description" in r["بررسی"])
    assert meta_row["وضعیت"] == "نیاز به اصلاح"
    assert meta_row["تعداد"] == "2 از 2"
    h1_row = next(r for r in rows if r["بررسی"] == "بیش از یک H1 در صفحه")
    assert h1_row["وضعیت"] == "قابل ارزیابی نیست"
    assert h1_row["تعداد"] == "—"
    assert by_name

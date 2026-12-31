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
    df = pd.DataFrame(
        {
            "url": ["https://x/a", "https://x/b", "https://x/c", "https://x/d"],
            "status": [200, 200, 200, 200],
            "title": ["short", good, good, "x" * 61],
            "meta": ["m" * 130] * 4,
            "h1_count": [1, 1, 1, 1],
            "images_no_alt": [0, 0, 0, 0],
        }
    )
    checks = _by_code(analyze_onpage(df))
    assert checks["title_short"]["urls"] == ["https://x/a"]
    assert checks["title_long"]["urls"] == ["https://x/d"]
    # the two pages with the same long-enough title are duplicates
    assert set(checks["title_duplicate"]["urls"]) == {"https://x/b", "https://x/c"}


def test_meta_missing_short_long_and_duplicate():
    df = pd.DataFrame(
        {
            "url": ["u1", "u2", "u3", "u4", "u5"],
            "status": [200] * 5,
            "title": ["t" * 55] * 5,
            "meta": ["", "s" * 50, "l" * 170, "d" * 130, "d" * 130],
        }
    )
    checks = _by_code(analyze_onpage(df))
    assert checks["meta_missing"]["urls"] == ["u1"]
    assert checks["meta_short"]["urls"] == ["u2"]
    assert checks["meta_long"]["urls"] == ["u3"]
    assert set(checks["meta_duplicate"]["urls"]) == {"u4", "u5"}
    assert len("s" * 50) < META_MIN


def test_redirects_and_errors_are_not_checked():
    df = pd.DataFrame(
        {
            "url": ["ok", "redir", "err"],
            "status": [200, 301, 404],
            "title": ["", "", ""],
            "meta": ["", "", ""],
        }
    )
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
    df = pd.DataFrame(
        {
            "url": [f"https://x/{i}" for i in range(n)],
            "status": [200] * n,
            "title": ["t" * 55] * n,
            "meta": [""] * n,
        }
    )
    c = _by_code(analyze_onpage(df))["meta_missing"]
    assert c["count"] == n
    assert len(c["urls"]) == 20


def test_h1_multiple_and_images_without_alt_detected():
    df = pd.DataFrame(
        {
            "url": ["one", "two"],
            "status": [200, 200],
            "title": ["t" * 55, "t" * 55],
            "meta": ["m" * 130, "m" * 130],
            "h1_count": [1, 3],
            "images_no_alt": [0, 2],
        }
    )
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
    df = pd.DataFrame(
        {
            "url": ["https://x.com/a", "https://x.com/b/", "https://x.com/c", "https://x.com/d"],
            "final_url": ["https://x.com/a", "https://x.com/b", "https://x.com/c", "https://x.com/d"],
            "status": [200, 200, 200, 200],
            "title": ["t" * 55] * 4,
            "meta": ["m" * 130] * 4,
            "canonical": [
                "https://x.com/a/",  # same page, trailing slash -> not a mismatch
                "https://x.com/b#top",  # same page, fragment -> not a mismatch
                "https://x.com/other",  # points elsewhere -> mismatch
                "",  # no canonical -> not a mismatch here
            ],
        }
    )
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


def _page_df(**cols):
    base = {
        "url": ["https://x.com/p"],
        "final_url": ["https://x.com/p"],
        "status": [200],
        "title": ["t" * 55],
        "meta": ["m" * 130],
    }
    base.update({k: v if isinstance(v, list) else [v] for k, v in cols.items()})
    return pd.DataFrame(base)


def test_redirect_chain_flagged_only_at_two_or_more_hops():
    df = pd.DataFrame(
        {
            "url": ["a", "b"],
            "final_url": ["a", "b"],
            "status": [200, 200],
            "title": ["t" * 55] * 2,
            "meta": ["m" * 130] * 2,
            "redirect_hops": [0, 2],
        }
    )
    assert _by_code(analyze_onpage(df))["redirect_chain"]["urls"] == ["b"]


def test_open_graph_and_twitter_checks():
    df = _page_df(og_title=[0], twitter_card=[""])
    checks = _by_code(analyze_onpage(df))
    assert checks["og_missing"]["count"] == 1
    assert checks["twitter_missing"]["count"] == 1
    df2 = _page_df(og_title=[1], twitter_card=["summary"])
    checks2 = _by_code(analyze_onpage(df2))
    assert checks2["og_missing"]["count"] == 0
    assert checks2["twitter_missing"]["count"] == 0


def test_breadcrumb_only_for_deep_pages():
    df = pd.DataFrame(
        {
            "url": ["https://x.com/", "https://x.com/shop/shirt"],
            "final_url": ["https://x.com/", "https://x.com/shop/shirt"],
            "status": [200, 200],
            "title": ["t" * 55] * 2,
            "meta": ["m" * 130] * 2,
            "schema_types": ["WebSite", "Product"],
        }
    )
    urls = _by_code(analyze_onpage(df))["breadcrumb_missing"]["urls"]
    assert urls == ["https://x.com/shop/shirt"]  # home page (0 segments) is not required to have it


def test_breadcrumb_present_is_not_flagged():
    df = pd.DataFrame(
        {
            "url": ["https://x.com/a/b"],
            "final_url": ["https://x.com/a/b"],
            "status": [200],
            "title": ["t" * 55],
            "meta": ["m" * 130],
            "schema_types": ["BreadcrumbList, Article"],
        }
    )
    assert _by_code(analyze_onpage(df))["breadcrumb_missing"]["count"] == 0


def test_security_headers_skip_unchecked_pages_and_http_only_for_hsts():
    df = pd.DataFrame(
        {
            "url": ["https://x.com/a", "http://x.com/b", "https://x.com/c"],
            "final_url": ["https://x.com/a", "http://x.com/b", "https://x.com/c"],
            "status": [200, 200, 200],
            "title": ["t" * 55] * 3,
            "meta": ["m" * 130] * 3,
            "headers_captured": [1, 1, 0],
            "hdr_hsts": ["", "", ""],
            "hdr_csp": ["", "", ""],
            "hdr_xcto": ["nosniff", "nosniff", ""],
        }
    )
    checks = _by_code(analyze_onpage(df))
    assert checks["hsts_missing"]["urls"] == ["https://x.com/a"]  # http page not required to send HSTS
    assert checks["csp_missing"]["urls"] == ["https://x.com/a", "http://x.com/b"]  # page c not captured
    assert checks["xcto_missing"]["count"] == 0


def test_new_checks_not_evaluable_without_columns():
    checks = _by_code(analyze_onpage(_page_df()))
    for code in [
        "redirect_chain",
        "og_missing",
        "twitter_missing",
        "breadcrumb_missing",
        "hsts_missing",
        "csp_missing",
        "xcto_missing",
    ]:
        assert checks[code]["status"] == "not_evaluable", code


def test_extract_page_records_og_twitter_hreflang_and_breadcrumb():
    from crawler.engine import CrawlConfig, _extract_page

    html = (
        "<html><head><title>T</title>"
        "<meta property='og:title' content='Hello'>"
        "<meta name='twitter:card' content='summary_large_image'>"
        "<link rel='alternate' hreflang='fa' href='/fa'>"
        "<link rel='alternate' hreflang='en' href='/en'>"
        '<script type=\'application/ld+json\'>{"@type": "BreadcrumbList"}</script>'
        "</head><body></body></html>"
    )
    cfg = CrawlConfig(start_url="https://example.com/")
    page, _, _, _ = _extract_page(
        "https://example.com/", "https://example.com/", 200, 1.0, html, "text/html", cfg, "example.com"
    )
    assert page["og_title"] == 1
    assert page["twitter_card"] == "summary_large_image"
    assert page["hreflang_count"] == 2
    assert "BreadcrumbList" in page["schema_types"]


def _site(urls, depths=None):
    n = len(urls)
    return pd.DataFrame(
        {
            "url": urls,
            "final_url": urls,
            "status": [200] * n,
            "title": ["t" * 55] * n,
            "meta": ["m" * 130] * n,
            "depth": depths if depths is not None else [0] + [1] * (n - 1),
        }
    )


def test_orphan_pages_need_an_inbound_link_from_another_page():
    urls = ["https://x.com/", "https://x.com/linked", "https://x.com/orphan", "https://x.com/self"]
    df = _site(urls, depths=[0, 1, 1, 1])
    links = pd.DataFrame(
        {
            "source": ["https://x.com/", "https://x.com/linked", "https://x.com/self"],
            "target": ["https://x.com/linked", "https://x.com/linked/", "https://x.com/self"],
            "type": ["internal", "internal", "internal"],
        }
    )
    c = _by_code(analyze_onpage(df, links))["orphan_pages"]
    # /linked has an inbound link (trailing slash ignored); /self only links to itself; home is the start page
    assert c["urls"] == ["https://x.com/orphan", "https://x.com/self"]


def test_orphan_check_ignores_external_links_and_needs_link_data():
    df = _site(["https://x.com/", "https://x.com/a"], depths=[0, 1])
    external_only = pd.DataFrame(
        {
            "source": ["https://x.com/"],
            "target": ["https://other.com/a"],
            "type": ["external"],
        }
    )
    assert _by_code(analyze_onpage(df, external_only))["orphan_pages"]["urls"] == ["https://x.com/a"]
    assert _by_code(analyze_onpage(df))["orphan_pages"]["status"] == "not_evaluable"


def _hreflang(url, alts):
    import json

    return url, json.dumps(alts)


def test_hreflang_return_and_self_reference():
    fa, en, bad = "https://x.com/fa", "https://x.com/en", "https://x.com/bad"
    # fa and en link to each other and to themselves: ok
    fa_map = [["fa", fa], ["en", en]]
    en_map = [["en", en], ["fa", fa]]
    # bad lists en, but en does not link back to bad
    bad_map = [["fa", bad], ["en", en]]
    df = pd.DataFrame(
        {
            "url": [fa, en, bad],
            "final_url": [fa, en, bad],
            "status": [200, 200, 200],
            "title": ["t" * 55] * 3,
            "meta": ["m" * 130] * 3,
            "depth": [1, 1, 1],
            "hreflang_map": [
                __import__("json").dumps(fa_map),
                __import__("json").dumps(en_map),
                __import__("json").dumps(bad_map),
            ],
        }
    )
    c = _by_code(analyze_onpage(df))["hreflang_return"]
    assert c["urls"] == [bad]


def test_hreflang_without_self_reference_is_flagged_and_empty_is_ignored():
    import json

    me = "https://x.com/only"
    df = pd.DataFrame(
        {
            "url": [me, "https://x.com/none"],
            "final_url": [me, "https://x.com/none"],
            "status": [200, 200],
            "title": ["t" * 55] * 2,
            "meta": ["m" * 130] * 2,
            "depth": [1, 1],
            "hreflang_map": [json.dumps([["en", "https://x.com/en-only"]]), ""],
        }
    )
    c = _by_code(analyze_onpage(df))["hreflang_return"]
    assert c["urls"] == [me]  # no self reference; the page with no hreflang is not flagged


def test_hreflang_check_not_evaluable_on_old_snapshots():
    df = _site(["https://x.com/"], depths=[0])
    assert _by_code(analyze_onpage(df))["hreflang_return"]["status"] == "not_evaluable"


def test_extract_page_stores_hreflang_targets_as_json():
    import json

    from crawler.engine import CrawlConfig, _extract_page

    html = (
        "<html><head>"
        "<link rel='alternate' hreflang='fa' href='/fa'>"
        "<link rel='alternate' hreflang='en' href='https://example.com/en'>"
        "</head><body></body></html>"
    )
    cfg = CrawlConfig(start_url="https://example.com/")
    page, _, _, _ = _extract_page(
        "https://example.com/", "https://example.com/", 200, 1.0, html, "text/html", cfg, "example.com"
    )
    assert json.loads(page["hreflang_map"]) == [["fa", "https://example.com/fa"], ["en", "https://example.com/en"]]
    assert page["hreflang_count"] == 2


def test_sitemap_page_with_depth_zero_is_still_an_orphan():
    """Regression: sitemap-discovered URLs have depth 0 but are not the start page."""
    df = pd.DataFrame(
        {
            "url": ["https://x.com/", "https://x.com/linked", "https://x.com/from-sitemap"],
            "final_url": ["https://x.com/", "https://x.com/linked", "https://x.com/from-sitemap"],
            "status": [200, 200, 200],
            "title": ["t" * 55] * 3,
            "meta": ["m" * 130] * 3,
            "depth": [0, 1, 0],
        }
    )
    links = pd.DataFrame({"source": ["https://x.com/"], "target": ["https://x.com/linked"], "type": ["internal"]})
    assert _by_code(analyze_onpage(df, links))["orphan_pages"]["urls"] == ["https://x.com/from-sitemap"]


def test_orphan_start_url_can_be_given_explicitly():
    df = pd.DataFrame(
        {
            "url": ["https://x.com/landing", "https://x.com/"],
            "final_url": ["https://x.com/landing", "https://x.com/"],
            "status": [200, 200],
            "title": ["t" * 55] * 2,
            "meta": ["m" * 130] * 2,
        }
    )
    links = pd.DataFrame({"source": ["https://x.com/"], "target": ["https://x.com/landing"], "type": ["internal"]})
    # Start page is "/" (given), so "/landing" is linked and "/" is excluded: nothing is an orphan.
    res = _by_code(analyze_onpage(df, links, start_url="https://x.com/"))["orphan_pages"]
    assert res["urls"] == []

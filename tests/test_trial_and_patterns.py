"""Phase 5: trial crawls of 5/10/20 pages, and per-project CSS/JSON-LD patterns applied to sample HTML."""

import pytest

from crawler import trial
from crawler.patterns import extract_with_patterns


def test_trial_sizes_are_5_10_20_and_mark_the_job():
    for size in (5, 10, 20):
        cfg = trial.trial_config({"start_url": "https://a.test/", "max_pages": 300}, size)
        assert cfg["max_pages"] == size and cfg["trial"] is True
        assert cfg["start_url"] == "https://a.test/"


@pytest.mark.parametrize("size", [1, 7, 50])
def test_other_trial_sizes_are_rejected(size):
    with pytest.raises(ValueError):
        trial.trial_config({"start_url": "https://a.test/"}, size)


def test_full_crawl_is_bounded_and_not_marked_as_trial():
    assert trial.full_config({"max_pages": 30}, 30)["trial"] is False
    assert trial.full_config({"max_pages": 30}, 100000)["max_pages"] == trial.FULL_MAX_PAGES_LIMIT
    assert trial.full_config({"max_pages": 30}, 0)["max_pages"] == 1


SAMPLE = """<html><head>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Product",
"name":"کفش ورزشی","sku":"SKU-77"}</script>
</head><body>
<h1 class="product-title">کفش ورزشی</h1>
<span class="price">۱۲۵٬۰۰۰ تومان</span>
</body></html>"""


def test_css_pattern_extracts_text_from_sample_html():
    out = extract_with_patterns(SAMPLE, [{"name": "قیمت", "method": "css", "expr": ".price", "attr": ""}])
    assert out == {"قیمت": "۱۲۵٬۰۰۰ تومان"}


def test_jsonld_pattern_reads_a_field_of_the_matching_type():
    out = extract_with_patterns(
        SAMPLE,
        [
            {"name": "SKU", "method": "jsonld", "expr": "Product", "attr": "sku"},
            {"name": "نام", "method": "jsonld", "expr": "Product", "attr": "name"},
        ],
    )
    assert out == {"SKU": "SKU-77", "نام": "کفش ورزشی"}


def test_jsonld_pattern_for_a_missing_type_is_empty_not_an_error():
    out = extract_with_patterns(SAMPLE, [{"name": "x", "method": "jsonld", "expr": "Recipe", "attr": "name"}])
    assert out == {"x": ""}


def test_pattern_with_an_invalid_selector_does_not_crash_the_crawl():
    out = extract_with_patterns(SAMPLE, [{"name": "bad", "method": "css", "expr": "##[[", "attr": ""}])
    assert "bad" in out  # value may be empty or an error marker; the rest of the page still works

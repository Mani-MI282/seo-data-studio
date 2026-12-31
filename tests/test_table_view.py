"""Phase 3: search, multi-column filters, column selection and export of result tables."""

import pandas as pd
import pytest

from domain import table_view as tv


@pytest.fixture
def pages():
    return pd.DataFrame(
        {
            "url": [
                "https://shop.test/",
                "https://shop.test/cart",
                "https://shop.test/blog/سئو",
                "https://shop.test/old",
            ],
            "status": ["200", "404", "200", "500"],
            "title": ["فروشگاه", "", "وبلاگ سئو", "قدیمی"],
            "word_count": ["820", "0", "45", "300"],
        }
    )


def test_search_matches_any_column_case_insensitively(pages):
    assert list(tv.filter_rows(pages, "CART")["url"]) == ["https://shop.test/cart"]
    assert list(tv.filter_rows(pages, "سئو")["url"]) == ["https://shop.test/blog/سئو"]


def test_empty_search_and_no_rules_return_everything(pages):
    assert len(tv.filter_rows(pages, "", [])) == 4


def test_multi_column_rules_are_and_combined(pages):
    rules = [
        {"column": "status", "op": "equals", "value": "200"},
        {"column": "word_count", "op": "lt", "value": "100"},
    ]
    out = tv.filter_rows(pages, "", rules)
    assert list(out["url"]) == ["https://shop.test/blog/سئو"]


def test_numeric_comparison_handles_persian_digits_and_thresholds(pages):
    assert len(tv.filter_rows(pages, "", [{"column": "word_count", "op": "ge", "value": "300"}])) == 2
    assert len(tv.filter_rows(pages, "", [{"column": "word_count", "op": "gt", "value": "300"}])) == 1


def test_non_numeric_threshold_returns_no_rows_instead_of_guessing(pages):
    out = tv.filter_rows(pages, "", [{"column": "word_count", "op": "gt", "value": "abc"}])
    assert out.empty


def test_empty_and_not_empty_treat_blank_and_nan_as_empty(pages):
    pages.loc[0, "title"] = "nan"
    empty = tv.filter_rows(pages, "", [{"column": "title", "op": "empty"}])
    assert set(empty["url"]) == {"https://shop.test/", "https://shop.test/cart"}
    assert len(tv.filter_rows(pages, "", [{"column": "title", "op": "not_empty"}])) == 2


def test_not_contains_excludes_matches(pages):
    out = tv.filter_rows(pages, "", [{"column": "url", "op": "not_contains", "value": "shop.test/blog"}])
    assert "https://shop.test/blog/سئو" not in set(out["url"])
    assert len(out) == 3


def test_unknown_column_or_operator_does_not_hide_rows(pages):
    assert len(tv.filter_rows(pages, "", [{"column": "nope", "op": "equals", "value": "x"}])) == 4
    assert len(tv.filter_rows(pages, "", [{"column": "status", "op": "regex", "value": "x"}])) == 4


def test_select_columns_keeps_requested_order_and_ignores_unknown(pages):
    out = tv.select_columns(pages, ["status", "missing", "url"])
    assert list(out.columns) == ["status", "url"]
    assert list(tv.select_columns(pages, []).columns) == list(pages.columns)


def test_export_is_utf8_bom_and_contains_only_filtered_rows(pages):
    filtered = tv.filter_rows(pages, "سئو")
    data = tv.to_csv_bytes(tv.select_columns(filtered, ["url", "title"]))
    assert data.startswith(b"\xef\xbb\xbf")
    text = data.decode("utf-8-sig")
    assert "blog" in text and "old" not in text
    assert text.splitlines()[0] == "url,title"

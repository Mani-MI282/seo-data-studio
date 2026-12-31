"""Phase 9: crawl comparison covers new URLs, removed URLs, and title and status changes."""

import pandas as pd

from domain.compare_crawl import compare_crawls


def _crawl(rows):
    return pd.DataFrame(rows, columns=["url", "title", "status"])


def test_new_removed_title_and_status_changes_are_reported():
    old = _crawl([("https://s/a", "A", 200), ("https://s/b", "B", 200), ("https://s/gone", "G", 200)])
    new = _crawl([("https://s/a", "A نو", 200), ("https://s/b", "B", 404), ("https://s/fresh", "F", 200)])
    out = compare_crawls(old, new)

    assert out["URLهای جدید"]["url"].to_list() == ["https://s/fresh"]
    assert out["URLهای حذف‌شده از پوشش"]["url"].to_list() == ["https://s/gone"]

    changes = out["تغییرات محتوا/وضعیت"].set_index("url")
    assert changes.loc["https://s/a", "title_جدید"] == "A نو"
    assert changes.loc["https://s/b", "status_قدیم"] == "200"
    assert changes.loc["https://s/b", "status_جدید"] == "404"
    assert "https://s/fresh" not in changes.index


def test_unchanged_pages_are_not_in_the_change_table():
    same = _crawl([("https://s/a", "A", 200)])
    out = compare_crawls(same, same.copy())
    assert out["تغییرات محتوا/وضعیت"].empty
    assert out["URLهای جدید"].empty

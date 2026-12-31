"""Phase 8: ready-made rules create prioritised tasks, never duplicates, and report missing data honestly."""

import pandas as pd
import pytest

from domain import rules


@pytest.fixture
def crawl():
    return pd.DataFrame(
        {
            "url": ["https://s.test/", "https://s.test/gone", "https://s.test/err", "https://s.test/thin"],
            "status": ["200", "404", "500", "200"],
            "title": ["خانه", "", "خطا", "صفحه"],
            "word_count": ["820", "0", "12", "20"],
        }
    )


def test_http_error_rule_matches_4xx_and_5xx_only(crawl):
    out = rules.build_tasks(crawl, "http_error")
    assert out["status"] == "ok"
    assert {t["url"] for t in out["tasks"]} == {"https://s.test/gone", "https://s.test/err"}
    assert all(t["priority"] == "بالا" for t in out["tasks"])


def test_empty_title_and_thin_content_use_their_own_priority(crawl):
    empty = rules.build_tasks(crawl, "empty_title")["tasks"]
    thin = rules.build_tasks(crawl, "thin_content")["tasks"]
    assert [t["url"] for t in empty] == ["https://s.test/gone"]
    assert {t["url"] for t in thin} == {"https://s.test/err", "https://s.test/gone", "https://s.test/thin"}
    assert all(t["priority"] == "متوسط" for t in thin)


def test_same_url_and_rule_is_not_created_twice(crawl):
    first = rules.build_tasks(crawl, "http_error")["tasks"]
    second = rules.build_tasks(crawl, "http_error", existing_tasks=first)
    assert second["tasks"] == []
    assert second["skipped_duplicates"] == 2


def test_duplicate_check_ignores_title_changes(crawl):
    existing = [{"url": "https://s.test/gone", "title": "عنوان قدیمی", "rule_key": "http_error"}]
    out = rules.build_tasks(crawl, "http_error", existing_tasks=existing)
    assert {t["url"] for t in out["tasks"]} == {"https://s.test/err"}


def test_rule_on_a_different_rule_does_not_block(crawl):
    existing = [{"url": "https://s.test/gone", "title": "", "rule_key": "empty_title"}]
    out = rules.build_tasks(crawl, "http_error", existing_tasks=existing)
    assert "https://s.test/gone" in {t["url"] for t in out["tasks"]}


def test_missing_column_is_not_evaluable_and_creates_nothing():
    no_status = pd.DataFrame({"url": ["https://a.test/"], "title": ["x"]})
    out = rules.build_tasks(no_status, "http_error")
    assert out["status"] == "not_evaluable"
    assert out["reason"] == rules.NOT_EVALUABLE
    assert out["tasks"] == []


def test_unknown_rule_key_is_not_evaluable(crawl):
    assert rules.build_tasks(crawl, "does_not_exist")["status"] == "not_evaluable"


def test_task_count_is_capped_per_run():
    big = pd.DataFrame({"url": [f"https://b.test/{i}" for i in range(200)], "status": ["404"] * 200})
    out = rules.build_tasks(big, "http_error")
    assert len(out["tasks"]) == rules.MAX_TASKS_PER_RUN

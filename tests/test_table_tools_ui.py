"""UI wiring for the result-table tools, driven through AppTest (no browser)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = str(Path(__file__).resolve().parents[1])

SCRIPT = f"""
import sys
sys.path.insert(0, {ROOT!r})
import pandas as pd
from ui.views import table_tools

df = pd.DataFrame({{
    "url": ["https://a.test/x", "https://a.test/cart", "https://a.test/blog"],
    "status": ["200", "404", "200"],
}})
SAVED = [{{"id": 7, "name": "وبلاگ", "search": "blog", "rules": [], "columns": ["url"]}}]
table_tools.render_table_tools(df, key="t", saved_views=SAVED, on_save=lambda n, s: None, on_delete=lambda v: None)
"""


def _caption(at):
    return [c.value for c in at.caption]


def test_search_narrows_rows_and_reports_count():
    at = AppTest.from_string(SCRIPT, default_timeout=60).run()
    assert not at.exception
    assert "3 از 3 ردیف" in _caption(at)
    at.text_input(key="t__search").input("cart").run()
    assert not at.exception
    assert "1 از 3 ردیف" in _caption(at)


def test_rule_with_column_operator_and_value_filters_rows():
    at = AppTest.from_string(SCRIPT, default_timeout=60).run()
    at.selectbox(key="t__rcol_0").select("status").run()
    at.selectbox(key="t__rop_0").select("equals").run()
    at.text_input(key="t__rval_0").input("200").run()
    assert not at.exception
    assert "2 از 3 ردیف" in _caption(at)


def test_applying_a_saved_view_sets_search_without_exception():
    at = AppTest.from_string(SCRIPT, default_timeout=60).run()
    at.selectbox(key="t__saved_pick").select(7).run()
    at.button(key="t__apply").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.text_input(key="t__search").value == "blog"
    assert "1 از 3 ردیف" in _caption(at)

"""Every navigation page renders without an exception when a project exists (AppTest, no browser)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import db
from services import projects as project_store
from ui.nav import ALL_NAV_IDS

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture(scope="module")
def seeded_project():
    db.init()
    pid = project_store.create_project("صفحه‌تست", domain="example.test", site_type="blog")
    return pid


@pytest.mark.parametrize("nav", ALL_NAV_IDS)
def test_page_renders_without_exception(nav, seeded_project):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["nav"] = nav
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_projects_page_shows_edit_and_delete_controls(seeded_project):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["nav"] = "projects"
    at.run()
    assert not at.exception
    labels = [b.label for b in at.button]
    assert "حذف دائمی این پروژه" in labels
    assert any(b.label in ("بایگانی پروژه", "بازگردانی از بایگانی") for b in at.button)

"""Phase 9: project-level notes and tags."""

import pytest

from services import db, project_notes, projects


@pytest.fixture
def pid():
    db.init()
    return projects.create_project("یادداشت‌ها")


def test_tags_are_split_on_comma_and_persian_comma_and_deduplicated():
    assert project_notes.parse_tags("SEO، Shop, seo ,  ,فروشگاه") == ["seo", "shop", "فروشگاه"]


def test_too_many_tags_are_rejected():
    with pytest.raises(ValueError):
        project_notes.parse_tags([f"t{i}" for i in range(project_notes.MAX_TAGS + 1)])


def test_long_tag_is_cut_not_rejected():
    tags = project_notes.parse_tags("x" * 100)
    assert len(tags[0]) == project_notes.MAX_TAG_LEN


def test_empty_text_and_overlong_text_are_rejected(pid):
    with pytest.raises(ValueError):
        project_notes.add_note(pid, "   ")
    with pytest.raises(ValueError):
        project_notes.add_note(pid, "ن" * (project_notes.MAX_TEXT + 1))


def test_note_round_trip_filter_by_tag_and_delete(pid):
    a = project_notes.add_note(pid, "پیگیری قیمت‌ها", "shop, price")
    project_notes.add_note(pid, "بلاگ را بازنویسی کنیم", "blog")
    assert len(project_notes.list_notes(pid)) == 2
    assert [n["text"] for n in project_notes.list_notes(pid, tag="PRICE")] == ["پیگیری قیمت‌ها"]
    assert project_notes.all_tags(pid) == ["blog", "price", "shop"]
    project_notes.delete_note(pid, a)
    assert [n["text"] for n in project_notes.list_notes(pid)] == ["بلاگ را بازنویسی کنیم"]


def test_notes_do_not_leak_between_projects(pid):
    other = projects.create_project("پروژه دیگر")
    project_notes.add_note(pid, "فقط این پروژه", "private")
    assert project_notes.list_notes(other) == []
    assert project_notes.all_tags(other) == []

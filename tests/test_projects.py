"""Phase 2: project lifecycle, import history, mapping templates, rejected-row split."""

import pandas as pd
import pytest

from services import db, ingest, projects


@pytest.fixture(autouse=True)
def _db():
    db.init()


def _make(name="پروژه تست"):
    return projects.create_project(name, domain="https://www.Example.com/path/", client="کارفرما", site_type="blog")


def test_create_normalizes_domain_and_stores_profile():
    pid = _make("الف")
    p = projects.get_project(pid)
    assert p["domain"] == "www.example.com"
    assert p["site_type"] == "blog" and p["language"] == "fa" and p["archived"] == 0


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_name_is_rejected(name):
    with pytest.raises(ValueError, match="نام پروژه"):
        projects.create_project(name)


def test_unknown_site_type_or_language_is_rejected():
    with pytest.raises(ValueError):
        projects.create_project("x", site_type="spaceship")
    with pytest.raises(ValueError):
        projects.create_project("x", language="klingon")


def test_update_keeps_exclude_patterns_clean():
    pid = _make("ویرایش")
    projects.update_project(
        pid,
        name="ویرایش شده",
        domain="shop.test",
        client="",
        site_type="ecommerce",
        language="fa",
        exclude_patterns="  /cart/* \n\n /login \n",
    )
    p = projects.get_project(pid)
    assert p["name"] == "ویرایش شده"
    assert p["exclude_patterns"] == "/cart/*\n/login"


def test_archive_hides_from_active_list_and_keeps_data():
    pid = _make("بایگانی")
    projects.set_archived(pid, True)
    assert pid not in [p["id"] for p in projects.list_active()]
    assert projects.get_project(pid) is not None
    projects.set_archived(pid, False)
    assert pid in [p["id"] for p in projects.list_active()]


def test_delete_requires_exact_name_and_keeps_project_on_mismatch():
    pid = _make("حذف امن")
    for wrong in ("", "حذف امن!", "Example", "حذف"):
        with pytest.raises(ValueError, match="نام دقیق"):
            projects.delete_project(pid, wrong)
    assert projects.get_project(pid) is not None


def test_delete_removes_snapshots_records_and_mappings_of_that_project_only():
    keep = _make("نگه‌داشته")
    gone = _make("حذف‌شده")
    df = pd.DataFrame({"url": ["https://a.test/"]})
    db.save_snapshot(gone, "x.csv", "crawl", df, "x.csv", digest="d1")
    db.save_snapshot(keep, "y.csv", "crawl", df, "y.csv", digest="d2")
    db.add_record(gone, "task", {"title": "t"})
    projects.save_mapping(gone, "قالب", {"url": "Address"})

    projects.delete_project(gone, "حذف‌شده")

    assert projects.get_project(gone) is None
    assert db.query("SELECT COUNT(*) n FROM snapshots WHERE project=?", (gone,))[0]["n"] == 0
    assert db.query("SELECT COUNT(*) n FROM records WHERE project=?", (gone,))[0]["n"] == 0
    assert db.query("SELECT COUNT(*) n FROM mappings WHERE project=?", (gone,))[0]["n"] == 0
    assert db.query("SELECT COUNT(*) n FROM snapshots WHERE project=?", (keep,))[0]["n"] == 1


def test_delete_snapshot_is_scoped_to_its_project():
    a = _make("الف-اسنپ")
    b = _make("ب-اسنپ")
    sid = db.save_snapshot(a, "z.csv", "crawl", pd.DataFrame({"url": ["https://z.test/"]}), "z.csv", digest="dz")
    with pytest.raises(ValueError):
        projects.delete_snapshot(b, sid)  # wrong project: must not delete
    assert db.query("SELECT id FROM snapshots WHERE id=?", (sid,))
    projects.delete_snapshot(a, sid)
    assert not db.query("SELECT id FROM snapshots WHERE id=?", (sid,))


def test_list_imports_is_newest_first_without_payload():
    pid = _make("تاریخچه")
    df = pd.DataFrame({"url": ["https://h.test/"]})
    first = db.save_snapshot(pid, "1.csv", "crawl", df, "1.csv", digest="h1")
    second = db.save_snapshot(pid, "2.csv", "crawl", df, "2.csv", digest="h2")
    rows = projects.list_imports(pid)
    assert [r["id"] for r in rows] == [second, first]
    assert "rows" not in rows[0]


def test_mapping_template_round_trip_and_validation():
    pid = _make("قالب نگاشت")
    mid = projects.save_mapping(pid, "قالب اسکرینمینگ", {"url": "Address", "title": "Title 1", "status": ""})
    tpl = [t for t in projects.list_mappings(pid) if t["id"] == mid][0]
    assert tpl["mapping"] == {"url": "Address", "title": "Title 1"}  # empty choices are dropped
    with pytest.raises(ValueError):
        projects.save_mapping(pid, "خالی", {"url": ""})
    with pytest.raises(ValueError):
        projects.save_mapping(pid, "   ", {"url": "Address"})


def test_split_rejected_flags_empty_and_invalid_urls_for_url_sources():
    d = pd.DataFrame(
        {
            "url": ["https://ok.test/a", "", "not a url", "/relative/path", "  "],
            "status": ["200", "404", "200", "200", "500"],
        }
    )
    valid, rejected = ingest.split_rejected(d, "screaming_frog")
    assert list(valid["url"]) == ["https://ok.test/a", "/relative/path"]
    assert len(rejected) == 3
    assert "دلیل رد" in rejected.columns
    assert rejected["دلیل رد"].str.contains("خالی").sum() == 2


def test_split_rejected_passes_non_url_sources_through():
    d = pd.DataFrame({"query": ["سئو", ""], "clicks": ["10", "2"]})
    valid, rejected = ingest.split_rejected(d, "gsc")
    assert len(valid) == 2 and rejected.empty


@pytest.mark.parametrize("name", ["site.dbseospider", "SITE.DBSEOSPIDER", "crawl.seospider", "x.spider"])
def test_screaming_frog_project_files_are_rejected_in_persian(name):
    msg = ingest.frog_project_error(name)
    assert msg and "CSV" in msg and "Screaming Frog" in msg


@pytest.mark.parametrize("name", ["crawl.csv", "export.xlsx", "dbseospider.txt", "spider"])
def test_normal_inputs_are_not_rejected(name):
    assert ingest.frog_project_error(name) is None

"""Navigation structure tests."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ui.nav import ALL_NAV_IDS, LEGACY_MAP, NAV_GROUPS, label_for, resolve_nav, workspace_for


def test_nav_groups_non_empty():
    assert len(NAV_GROUPS) >= 3
    assert all(g["items"] for g in NAV_GROUPS)


def test_all_ids_unique():
    assert len(ALL_NAV_IDS) == len(set(ALL_NAV_IDS))


def test_legacy_map_covers_old_labels():
    for old in [
        "داشبورد",
        "ورود داده",
        "تحلیل داده",
        "مقایسه Snapshot",
        "موتور قوانین",
        "پرونده URL",
        "تسک‌ها",
        "گزارش و پشتیبان",
    ]:
        assert old in LEGACY_MAP
        assert LEGACY_MAP[old] in ALL_NAV_IDS


def test_resolve_and_label():
    assert resolve_nav("dashboard") == "dashboard"
    assert resolve_nav("داشبورد") == "dashboard"
    assert label_for("dashboard")
    assert workspace_for("crawler") == "data"
    assert workspace_for("dashboard") == "home"

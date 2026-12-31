"""Design-system checks: WCAG contrast, token use, no raw-HTML injection."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from ui import theme  # noqa: E402

MODES = ["dark", "light"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("fg,bg", theme.TEXT_ON_SURFACE_PAIRS)
def test_text_meets_wcag_aa(mode, fg, bg):
    p = theme.PALETTES[mode]
    ratio = theme.contrast_ratio(p[fg], p[bg])
    assert ratio >= 4.5, f"{mode}: {fg} on {bg} is {ratio:.2f}:1, needs 4.5:1"


def test_contrast_helper_matches_known_values():
    # black on white is 21:1 by definition of WCAG
    assert round(theme.contrast_ratio("#000000", "#FFFFFF"), 1) == 21.0
    assert round(theme.contrast_ratio("#FFFFFF", "#FFFFFF"), 1) == 1.0


@pytest.mark.parametrize("mode", MODES)
def test_css_uses_every_token_and_no_leftovers(mode):
    css = theme.build_css(mode)
    p = theme.PALETTES[mode]
    for value in ("--bg:", "--surface:", "--text:", "--primary:", "--focus:"):
        assert value in css
    assert p["primary"] in css and p["text"] in css
    assert "${" not in css, "template placeholder left unfilled"


def test_unknown_mode_falls_back_to_dark():
    assert theme.build_css("nonsense") == theme.build_css("dark")


def test_theme_does_not_inject_raw_html():
    import ast

    tree = ast.parse(Path(theme.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                assert kw.arg != "unsafe_allow_html", "theme must not pass unsafe_allow_html"
    calls = [ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert "st.html" in calls


def test_primary_button_text_is_readable_on_its_fill():
    for mode in MODES:
        p = theme.PALETTES[mode]
        assert theme.contrast_ratio(p["primary_text"], p["primary"]) >= 4.5


def test_mode_switch_only_accepts_known_modes():
    import streamlit as st

    st.session_state.clear()
    theme.set_theme_mode("light")
    assert theme.get_theme_mode() == "light"
    theme.set_theme_mode("purple")
    assert theme.get_theme_mode() == "dark"

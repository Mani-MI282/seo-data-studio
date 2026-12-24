"""Visual tokens and global RTL/theme CSS injection."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
STYLES_PATH = Path(__file__).resolve().parent / "styles.css"

ACCENTS = {
    "#2563EB": {"label": "آبی اصلی", "dark": "#60A5FA", "dark_hover": "#93C5FD"},
    "#0284C7": {"label": "آبی آسمانی", "dark": "#38BDF8", "dark_hover": "#7DD3FC"},
    "#7C3AED": {"label": "بنفش", "dark": "#A78BFA", "dark_hover": "#C4B5FD"},
    "#0D9488": {"label": "سبز آبی", "dark": "#2DD4BF", "dark_hover": "#5EEAD4"},
}
DEFAULT_ACCENT = "#2563EB"

FONT_SIZES = {"small": "13px", "medium": "14px", "large": "15.5px"}
THEME_LABELS = {"light": "روشن", "dark": "تاریک", "system": "همگام با سیستم"}
THEME_ICONS = {"light": "sun", "dark": "moon", "system": "monitor"}


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def _rgba(value: str, alpha: float) -> str:
    r, g, b = _hex_to_rgb(value)
    return f"rgba({r}, {g}, {b}, {alpha})"


def _light_palette(accent: str) -> dict[str, str]:
    return {
        "bg": "#F5F7FB",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "surface_tertiary": "#EEF2F7",
        "text": "#172033",
        "text_secondary": "#64748B",
        "border": "#E2E8F0",
        "sidebar": "#111C2E",
        "sidebar_text": "#E2E8F0",
        "sidebar_muted": "#94A3B8",
        "sidebar_border": "#243247",
        "primary": accent,
        "primary_hover": _rgba(accent, 0.88),
        "primary_soft": _rgba(accent, 0.085),
        "focus_ring": _rgba(accent, 0.18),
        "accent": "#38BDF8",
        "success": "#16A34A",
        "success_soft": "rgba(22, 163, 74, 0.11)",
        "warning": "#D97706",
        "warning_soft": "rgba(217, 119, 6, 0.12)",
        "danger": "#DC2626",
        "danger_soft": "rgba(220, 38, 38, 0.10)",
        "shadow": "0 1px 2px rgba(15, 23, 42, 0.04), 0 8px 24px rgba(15, 23, 42, 0.04)",
        "scrollbar": "#CBD5E1",
        "scheme": "light",
    }


def _dark_palette(accent: str) -> dict[str, str]:
    meta = ACCENTS.get(accent, ACCENTS[DEFAULT_ACCENT])
    primary = meta["dark"]
    return {
        "bg": "#0B1220",
        "surface": "#111C2E",
        "surface_alt": "#0F192A",
        "surface_tertiary": "#1B2A40",
        "text": "#E2E8F0",
        "text_secondary": "#94A3B8",
        "border": "#243247",
        "sidebar": "#0A1322",
        "sidebar_text": "#E2E8F0",
        "sidebar_muted": "#94A3B8",
        "sidebar_border": "#1E2D42",
        "primary": primary,
        "primary_hover": meta["dark_hover"],
        "primary_soft": _rgba(primary, 0.14),
        "focus_ring": _rgba(primary, 0.28),
        "accent": "#38BDF8",
        "success": "#22C55E",
        "success_soft": "rgba(34, 197, 94, 0.15)",
        "warning": "#F59E0B",
        "warning_soft": "rgba(245, 158, 11, 0.15)",
        "danger": "#F87171",
        "danger_soft": "rgba(248, 113, 113, 0.15)",
        "shadow": "0 1px 2px rgba(0, 0, 0, 0.25), 0 10px 30px rgba(0, 0, 0, 0.18)",
        "scrollbar": "#334155",
        "scheme": "dark",
    }


def _vars_block(palette: dict[str, str], prefs: dict) -> str:
    accent = prefs.get("accent") or DEFAULT_ACCENT
    if accent not in ACCENTS:
        accent = DEFAULT_ACCENT
    font_size = FONT_SIZES.get(prefs.get("font_size", "medium"), FONT_SIZES["medium"])
    lines = [f"--sds-{key}: {value};" for key, value in palette.items() if key != "scheme"]
    lines.append(f"--sds-font-size: {font_size};")
    lines.append("color-scheme: " + palette["scheme"] + ";")
    return ":root {\n  " + "\n  ".join(lines) + "\n}"


def build_css(prefs: dict | None = None) -> str:
    prefs = prefs or {}
    accent = prefs.get("accent") or DEFAULT_ACCENT
    if accent not in ACCENTS:
        accent = DEFAULT_ACCENT
    theme = prefs.get("theme", "system")
    light = _vars_block(_light_palette(accent), prefs)
    dark = _vars_block(_dark_palette(accent), prefs)

    if theme == "dark":
        variables = dark
    elif theme == "light":
        variables = light
    else:
        variables = light + "\n@media (prefers-color-scheme: dark) {\n" + dark + "\n}"

    sidebar_width = "78px" if prefs.get("sidebar_collapsed") else "276px"
    variables += f"\n:root {{ --sds-sidebar-width: {sidebar_width}; }}"

    try:
        base_css = STYLES_PATH.read_text(encoding="utf-8")
    except OSError:
        base_css = ""
    return f"<style>\n{variables}\n{base_css}\n</style>"


def inject(prefs: dict | None = None) -> None:
    st.markdown(build_css(prefs), unsafe_allow_html=True)

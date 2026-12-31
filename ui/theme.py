"""Visual system for SEO Data Studio: colour tokens, WCAG contrast, Persian typography.

Design rules
- Every text colour is checked against its background (WCAG 2.1 AA, see tests/test_theme.py).
- Colours live in PALETTES only; the CSS is generated from them, never hand-copied.
- CSS is injected with st.html, not with unsafe_allow_html.
- Selectors use data-testid names that exist in the Streamlit version pinned in requirements.txt.
"""

from __future__ import annotations

from string import Template

import streamlit as st

# Solid colours only, so contrast can be computed exactly.
PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0F0D1A",
        "surface": "#1A1630",
        "surface_alt": "#241E40",
        "text": "#F5F3FF",
        "muted": "#D8CCFF",
        "border": "#4C3F7A",
        "accent": "#C4B5FD",
        "primary": "#7C3AED",
        "primary_text": "#FFFFFF",
        "sidebar": "#17122B",
        "sidebar_text": "#F5F3FF",
        "sidebar_muted": "#D8CCFF",
        "focus": "#C4B5FD",
    },
    "light": {
        "bg": "#F7F5FF",
        "surface": "#FFFFFF",
        "surface_alt": "#EFEAFE",
        "text": "#1E1B2E",
        "muted": "#4C4670",
        "border": "#C9BFEA",
        "accent": "#6D28D9",
        "primary": "#6D28D9",
        "primary_text": "#FFFFFF",
        "sidebar": "#17122B",
        "sidebar_text": "#F5F3FF",
        "sidebar_muted": "#D8CCFF",
        "focus": "#6D28D9",
    },
}

# Pairs that must meet WCAG AA for normal text (4.5:1).
TEXT_ON_SURFACE_PAIRS = [
    ("text", "bg"),
    ("text", "surface"),
    ("text", "surface_alt"),
    ("muted", "bg"),
    ("muted", "surface"),
    ("muted", "surface_alt"),
    ("primary_text", "primary"),
    ("sidebar_text", "sidebar"),
    ("sidebar_muted", "sidebar"),
]


def _channel(c: int) -> float:
    x = c / 255
    return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    lf, lb = luminance(fg), luminance(bg)
    hi, lo = max(lf, lb), min(lf, lb)
    return (hi + 0.05) / (lo + 0.05)


def get_theme_mode() -> str:
    return st.session_state.get("theme_mode", "dark")


def set_theme_mode(mode: str) -> None:
    st.session_state["theme_mode"] = mode if mode in ("dark", "light") else "dark"


_CSS = Template(
    """
:root {
  --bg: ${bg}; --surface: ${surface}; --surface-alt: ${surface_alt};
  --text: ${text}; --muted: ${muted}; --border: ${border}; --accent: ${accent};
  --primary: ${primary}; --primary-text: ${primary_text}; --focus: ${focus};
  --sidebar: ${sidebar}; --sidebar-text: ${sidebar_text}; --sidebar-muted: ${sidebar_muted};
  --radius: 14px; --radius-sm: 10px;
  --font: Vazirmatn, Tahoma, "Segoe UI", system-ui, sans-serif;
}
.stApp {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font);
}
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label, .stApp .stMarkdown {
  color: var(--text);
  text-align: right;
}
.stApp .stCaption, .stApp [data-testid="stCaptionContainer"] { color: var(--muted) !important; }
.main .block-container { padding-top: 1rem; max-width: 1360px; }

/* Cards: metric tiles */
[data-testid="stMetric"] {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.12);
}
[data-testid="stMetricLabel"] { color: var(--muted) !important; }
[data-testid="stMetricValue"] { color: var(--text) !important; }

/* Buttons */
[data-testid="stBaseButton-primary"] {
  background: var(--primary) !important;
  color: var(--primary-text) !important;
  border: 1px solid var(--primary) !important;
  border-radius: var(--radius-sm) !important;
  font-weight: 600;
}
[data-testid="stBaseButton-primary"]:hover { filter: brightness(1.08); }
[data-testid="stBaseButton-secondary"] {
  background: var(--surface-alt) !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-sm) !important;
}

/* Inputs */
.stTextInput input, .stNumberInput input, .stTextArea textarea {
  background: var(--surface-alt) !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-sm) !important;
}

/* Keyboard focus is always visible */
:focus-visible { outline: 2px solid var(--focus) !important; outline-offset: 2px; }

/* Sidebar keeps its dark surface in both modes */
[data-testid="stSidebar"] {
  background: var(--sidebar) !important;
  border-left: 1px solid var(--border);
}
[data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] p, [data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color: var(--sidebar-text) !important; }
[data-testid="stSidebar"] .stCaption, [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
  color: var(--sidebar-muted) !important;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
  background: rgba(255, 255, 255, 0.06) !important;
  color: var(--sidebar-text) !important;
  border: 1px solid rgba(196, 181, 253, 0.3) !important;
  text-align: right;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
  background: var(--primary) !important;
  color: var(--primary-text) !important;
}

/* Layout: right-to-left app, sidebar on the right (same placement as before) */
div[data-testid="stAppViewContainer"] { direction: rtl; }
section[data-testid="stSidebar"] { left: auto !important; right: 0 !important; }

#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
"""
)


def build_css(mode: str) -> str:
    """CSS for one mode. Unknown modes fall back to dark."""
    palette = PALETTES.get(mode, PALETTES["dark"])
    return "<style>" + _CSS.substitute(palette) + "</style>"


def inject_theme() -> None:
    """Apply the design system for the current mode (no raw HTML blocks; see module docstring)."""
    st.html(build_css(get_theme_mode()))

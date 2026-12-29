"""Brighter glass dark theme + RTL-friendly layout helpers."""
from __future__ import annotations
import streamlit as st

def get_theme_mode() -> str:
    return st.session_state.get("theme_mode", "dark")

def set_theme_mode(mode: str) -> None:
    st.session_state["theme_mode"] = mode if mode in ("dark", "light") else "dark"

def inject_theme() -> None:
    dark = get_theme_mode() != "light"
    if dark:
        bg = "#12121A"
        side = "rgba(24,20,40,0.94)"
        card = "rgba(40,34,64,0.72)"
        text, muted = "#FAFAFA", "#C4B5FD"
        border = "rgba(167,139,250,0.35)"
        input_bg = "rgba(30,26,48,0.9)"
    else:
        bg = "#F5F3FF"
        side = "rgba(30,20,50,0.96)"
        card = "rgba(255,255,255,0.8)"
        text, muted = "#0F172A", "#6D28D9"
        border = "rgba(124,58,237,0.25)"
        input_bg = "#fff"
    css = f"""
    <style>
    .stApp {{
      background:
        radial-gradient(1000px 500px at 80% -10%, rgba(167,139,250,0.28), transparent 55%),
        radial-gradient(800px 400px at 0% 20%, rgba(124,58,237,0.18), transparent 50%),
        {bg};
      color: {text};
    }}
    [data-testid="stSidebar"] {{
      background: {side} !important;
      border-left: 1px solid {border};
      backdrop-filter: blur(16px);
    }}
    /* attempt sidebar on the right */
    section[data-testid="stSidebar"] {{
      left: auto !important;
      right: 0 !important;
      order: 2;
    }}
    div[data-testid="stAppViewContainer"] {{
      direction: rtl;
    }}
    [data-testid="stSidebar"] * {{ color: #F5F3FF !important; }}
    [data-testid="stSidebar"] .stButton > button {{
      border-radius: 12px !important;
      text-align: right !important;
      justify-content: flex-start !important;
      background: rgba(255,255,255,0.06) !important;
      border: 1px solid rgba(167,139,250,0.25) !important;
    }}
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {{
      background: linear-gradient(135deg,#7C3AED,#A78BFA) !important;
      border: none !important;
    }}
    .main .block-container {{ padding-top: 1rem; max-width: 1360px; }}
    h1,h2,h3,p,label,.stMarkdown {{ text-align: right; }}
    div[data-testid="stMetric"], div[data-testid="stVerticalBlockBorderWrapper"] {{
      background: {card} !important;
      border: 1px solid {border} !important;
      border-radius: 16px !important;
      backdrop-filter: blur(12px);
    }}
    .stTextInput input, .stNumberInput input, .stTextArea textarea {{
      background: {input_bg} !important; color: {text} !important; border-radius: 12px !important;
    }}
    .stButton > button[kind="primary"] {{
      background: linear-gradient(135deg,#7C3AED,#A78BFA) !important; color: #fff !important;
    }}
    #MainMenu, footer {{ visibility: hidden; }}
    header[data-testid="stHeader"] {{ background: transparent; }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

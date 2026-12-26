"""Professional dense theme — dark/light."""
from __future__ import annotations

import streamlit as st

PURPLE = "#8B5CF6"
PURPLE_DEEP = "#6D28D9"
SUCCESS = "#34D399"
WARNING = "#FBBF24"
DANGER = "#F87171"

THEME_COLORS = {
    "dark": {
        "bg": "#09090F",
        "panel": "#101018",
        "card": "#14141F",
        "border": "rgba(148,163,184,0.14)",
        "text": "#F1F5F9",
        "text_sec": "#94A3B8",
        "accent": PURPLE,
        "shadow": "0 8px 24px rgba(0,0,0,0.35)",
        "sidebar_bg": "#0C0C14",
        "input_bg": "#161622",
    },
    "light": {
        "bg": "#F4F4F7",
        "panel": "#FFFFFF",
        "card": "#FFFFFF",
        "border": "rgba(15,23,42,0.08)",
        "text": "#0F172A",
        "text_sec": "#64748B",
        "accent": PURPLE_DEEP,
        "shadow": "0 6px 18px rgba(15,23,42,0.06)",
        "sidebar_bg": "#0F0F18",
        "input_bg": "#FFFFFF",
    },
}


def get_theme_mode() -> str:
    return st.session_state.get("theme_mode", "dark")


def set_theme_mode(mode: str) -> None:
    st.session_state["theme_mode"] = mode if mode in ("dark", "light") else "dark"


def inject_theme() -> None:
    mode = get_theme_mode()
    c = THEME_COLORS[mode]
    accent, text, text_sec = c["accent"], c["text"], c["text_sec"]
    card, border, bg, panel = c["card"], c["border"], c["bg"], c["panel"]
    shadow, sidebar_bg, input_bg = c["shadow"], c["sidebar_bg"], c["input_bg"]

    css = f"""
    <style>
    html, body, [class*="css"]  {{ font-family: 'Segoe UI', Tahoma, 'Noto Sans Arabic', sans-serif; }}
    .stApp {{ background: {bg}; color: {text}; direction: rtl; }}
    .stApp > div {{ direction: rtl; }}
    [data-testid="stAppViewContainer"] {{ direction: rtl; }}
    [data-testid="stHeader"] {{ direction: rtl; }}
    /* sidebar to the right for RTL */
    section.main {{ direction: rtl; }}
    [data-testid="stSidebar"] {{
        direction: rtl !important;
    }}
    /* reverse main layout so sidebar sits on the right */
    div[data-testid="stAppViewContainer"] > .main {{
        direction: rtl;
    }}
    /* Streamlit 1.3x structure: flex reverse on block parent when possible */
    .stApp [data-testid="stSidebar"] {{
        transform: none;
    }}
    /* Force text alignment */
    .stMarkdown, .stText, label, p, h1, h2, h3, .stCaption {{
        text-align: right !important;
        direction: rtl !important;
    }}
    /* dataframes keep LTR for URLs via .sds-ltr */
    .sds-ltr, .sds-url, code, pre {{
        direction: ltr !important; text-align: left !important; unicode-bidi: embed;
    }}
    /* buttons in sidebar align right */
    [data-testid="stSidebar"] .stButton > button {{
        direction: rtl !important;
        text-align: right !important;
        justify-content: flex-start !important;
    }}
    /* columns flow RTL */
    [data-testid="column"] {{ direction: rtl; }}
    /* number inputs and selects */
    .stSelectbox, .stTextInput, .stNumberInput, .stTextArea {{
        direction: rtl;
    }}
    /* topbar meta already flex */
    .sds-topbar {{ direction: rtl; }}
    .sds-topbar-meta {{ direction: rtl; }}
    /* job dock */
    .sds-jobdock {{ direction: rtl; }}
    .sds-jobdock-left {{ direction: rtl; }}

    .stApp {{ background: {bg}; color: {text}; }}
    [data-testid="stSidebar"] {{
        background: {sidebar_bg} !important;
        border-left: 1px solid rgba(139,92,246,0.18);
        min-width: 272px !important;
    }}
    [data-testid="stSidebar"] * {{ color: #E2E8F0 !important; }}
    [data-testid="stSidebar"] .sds-side-label {{
        color: #64748B !important; letter-spacing: .04em; font-size: 0.68rem !important;
        text-transform: uppercase; margin: 10px 0 6px 0;
    }}
    [data-testid="stSidebar"] .stButton > button {{
        background: transparent !important;
        border: 1px solid transparent !important;
        color: #CBD5E1 !important;
        border-radius: 10px !important;
        padding: 0.45rem 0.7rem !important;
        font-weight: 600 !important;
        justify-content: flex-start !important;
        text-align: right !important;
    }}
    [data-testid="stSidebar"] .stButton > button:hover {{
        background: rgba(139,92,246,0.12) !important;
        border-color: rgba(139,92,246,0.25) !important;
        color: #fff !important;
    }}
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {{
        background: rgba(139,92,246,0.22) !important;
        border: 1px solid rgba(139,92,246,0.45) !important;
        color: #F5F3FF !important;
        box-shadow: inset 3px 0 0 {accent};
    }}
    .main .block-container {{
        padding-top: 0.85rem; padding-bottom: 5rem; max-width: 1360px;
    }}
    h1,h2,h3 {{ color: {text} !important; font-weight: 700 !important; text-align: right; }}
    p, label, .stMarkdown {{ text-align: right; color: {text}; }}
    .stTextInput input, .stNumberInput input, .stSelectbox [data-baseweb="select"] > div,
    .stTextArea textarea {{
        background: {input_bg} !important; color: {text} !important;
        border-radius: 10px !important; border: 1px solid {border} !important;
    }}
    div[data-testid="stMetric"] {{
        background: {card}; border: 1px solid {border}; border-radius: 12px; padding: 10px 12px;
    }}
    .sds-brand {{
        display:flex; flex-direction: row-reverse; align-items:center; gap:10px; padding: 4px 0 14px 0;
        border-bottom: 1px solid rgba(139,92,246,0.22); margin-bottom: 8px;
    }}
    .sds-brand-mark {{
        width: 34px; height: 34px; border-radius: 10px;
        background: linear-gradient(135deg, {PURPLE_DEEP}, {PURPLE});
        display:flex; align-items:center; justify-content:center;
        color:#fff !important; font-weight: 900; font-size: 0.95rem;
    }}
    .sds-brand-name {{ font-weight: 800; font-size: 0.95rem; color:#F8FAFC !important; margin:0; }}
    .sds-brand-sub {{ font-size: 0.65rem; color:#64748B !important; margin:0; }}
    .sds-side-sep {{ height:1px; background: rgba(148,163,184,0.12); margin: 12px 0; }}
    .sds-side-foot {{ color:#475569 !important; font-size: 0.65rem; margin-top: 8px; }}
    .sds-topbar {{
        display:flex; justify-content:space-between; align-items:center; gap:16px;
        padding: 12px 16px; margin-bottom: 14px;
        background: {panel}; border: 1px solid {border}; border-radius: 14px;
        box-shadow: {shadow};
    }}
    .sds-topbar-title {{ font-size: 1.05rem; font-weight: 800; color: {text}; margin:0; }}
    .sds-topbar-sub {{ font-size: 0.75rem; color: {text_sec}; margin-top: 2px; }}
    .sds-topbar-meta {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; justify-content:flex-end; }}
    .sds-top-pill {{
        background: rgba(139,92,246,0.15); color: {accent}; border: 1px solid rgba(139,92,246,0.28);
        border-radius: 999px; padding: 4px 10px; font-size: 0.72rem; font-weight: 700;
    }}
    .sds-top-muted {{ color: {text_sec}; font-size: 0.72rem; }}
    .sds-top-badge {{
        background: rgba(248,113,113,0.15); color: {DANGER}; border-radius: 999px;
        padding: 4px 10px; font-size: 0.72rem; font-weight: 700;
    }}
    .sds-top-job {{
        background: rgba(52,211,153,0.12); color: {SUCCESS}; border-radius: 999px;
        padding: 4px 10px; font-size: 0.72rem; font-weight: 700;
    }}
    .sds-header {{
        display:flex; justify-content:space-between; align-items:flex-start;
        margin-bottom: 12px; padding-bottom: 8px; border-bottom: 1px solid {border};
    }}
    .sds-header-title {{ font-size: 1.25rem; font-weight: 800; margin: 0; color: {text}; }}
    .sds-header-sub {{ margin: 4px 0 0 0; color: {text_sec}; font-size: 0.85rem; }}
    .sds-page-title {{
        font-size: 1.05rem; font-weight: 800; color: {text}; margin: 4px 0 10px 0;
        padding-right: 10px; border-right: 3px solid {accent};
    }}
    .sds-badge {{
        display:inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.72rem;
        font-weight: 700; border: 1px solid transparent;
    }}
    .sds-badge-success {{ background:rgba(52,211,153,0.12); color:{SUCCESS}; border-color:rgba(52,211,153,0.28); }}
    .sds-badge-warning {{ background:rgba(251,191,36,0.12); color:{WARNING}; border-color:rgba(251,191,36,0.28); }}
    .sds-badge-danger {{ background:rgba(248,113,113,0.12); color:{DANGER}; border-color:rgba(248,113,113,0.28); }}
    .sds-badge-info {{ background:rgba(139,92,246,0.14); color:{accent}; }}
    .sds-card {{
        background: {card}; border: 1px solid {border}; border-radius: 14px;
        padding: 14px 16px; margin-bottom: 10px; box-shadow: {shadow};
    }}
    .sds-card-title {{ font-size: 0.72rem; color: {text_sec}; margin: 0 0 4px 0; font-weight: 600; }}
    .sds-card-value {{ font-size: 1.55rem; font-weight: 800; color: {text}; margin: 0; line-height: 1.15; }}
    .sds-card-value.primary {{ color: {accent}; }}
    .sds-card-value.danger {{ color: {DANGER}; }}
    .sds-card-value.warning {{ color: {WARNING}; }}
    .sds-card-value.success {{ color: {SUCCESS}; }}
    .sds-card-hint {{ font-size: 0.72rem; color: {text_sec}; margin-top: 4px; }}
    .sds-progress {{ height: 6px; background: {border}; border-radius: 999px; overflow: hidden; margin-top: 8px; }}
    .sds-progress > span {{ display:block; height:100%; background: linear-gradient(90deg,{PURPLE_DEEP},{accent}); border-radius:999px; }}
    .sds-actions {{ display:flex; flex-direction:column; gap:8px; margin: 8px 0 14px 0; }}
    .sds-action {{
        display:flex; gap:12px; align-items:flex-start; padding: 12px 14px;
        border-radius: 12px; border: 1px solid {border}; background: {card};
    }}
    .sds-action-num {{
        width: 26px; height: 26px; border-radius: 8px; background: rgba(139,92,246,0.18);
        color: {accent}; display:flex; align-items:center; justify-content:center;
        font-weight: 800; font-size: 0.8rem; flex-shrink: 0;
    }}
    .sds-action-title {{ font-weight: 700; color: {text}; font-size: 0.9rem; }}
    .sds-action-detail {{ color: {text_sec}; font-size: 0.78rem; margin-top: 2px; }}
    .sds-action-danger {{ border-color: rgba(248,113,113,0.25); }}
    .sds-action-warning {{ border-color: rgba(251,191,36,0.25); }}
    .sds-empty {{
        text-align:center; padding: 36px 18px; color: {text_sec};
        border: 1px dashed {border}; border-radius: 14px; background: {card};
    }}
    .sds-empty-hint {{ margin-top: 8px; color: {accent}; font-size: 0.85rem; font-weight: 600; }}
    .sds-jobdock {{
        position: fixed; bottom: 0; left: 0; right: 0; z-index: 999;
        background: rgba(12,12,20,0.94); border-top: 1px solid rgba(139,92,246,0.28);
        padding: 10px 18px 12px 18px; backdrop-filter: blur(10px);
        display: flex; flex-direction: column; gap: 6px;
    }}
    .sds-jobdock-left {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; color:#E2E8F0; font-size: 0.82rem; }}
    .sds-jobdock-dot {{ width:8px; height:8px; border-radius:50%; display:inline-block; }}
    .sds-jobdock-dot-running, .sds-jobdock-dot-queued {{ background: {SUCCESS}; box-shadow: 0 0 0 4px rgba(52,211,153,0.15); }}
    .sds-jobdock-dot-failed {{ background: {DANGER}; }}
    .sds-jobdock-dot-completed {{ background: {PURPLE}; }}
    .sds-jobdock-bar {{ height: 4px; background: rgba(148,163,184,0.2); border-radius: 999px; overflow:hidden; }}
    .sds-jobdock-bar > span {{ display:block; height:100%; background: linear-gradient(90deg,{PURPLE_DEEP},{accent}); }}
    .sds-ltr, .sds-url {{ direction:ltr; text-align:left; unicode-bidi:embed; font-family: 'Segoe UI', Consolas, monospace; }}
    #MainMenu {{ visibility: hidden; }}
    footer {{ visibility: hidden; }}
    header[data-testid="stHeader"] {{ background: transparent; }}
    
    /* try flip sidebar to right */
    .stApp > div[data-testid="stAppViewContainer"] {{
        flex-direction: row-reverse !important;
    }}
    div[data-testid="stAppViewContainer"] .main {{
        margin-left: 0 !important;
    }}

    /* sidebar-right-rtl: move sidebar to visual right */
    @media (min-width: 768px) {{
      section[data-testid="stSidebar"] {{
        left: auto !important;
        right: 0 !important;
        border-left: none !important;
        border-right: 1px solid rgba(139,92,246,0.18) !important;
      }}
      section[data-testid="stSidebar"][aria-expanded="true"] {{
        position: relative;
      }}
      div[data-testid="stAppViewContainer"] {{
        margin-right: 0 !important;
      }}
      /* content padding when sidebar open - Streamlit uses margin-left; mirror it */
      .main .block-container {{
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
      }}
    }}
    [data-testid="stToolbar"] {{ direction: ltr; }}

    .stProgress > div > div > div > div {{
        background: linear-gradient(90deg, {PURPLE_DEEP}, {accent}) !important;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

"""Shared look for every Streamlit page (same palette and fonts as the original demo)."""
import streamlit as st

FONTS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
"""

CSS = """
<style>
:root {
  --paper: #121B2E;
  --paper-raised: #1B2740;
  --ink: #EDEFF2;
  --ink-soft: #9AA7BD;
  --rule: #2E3B57;
  --brass: #D8A85C;
  --brass-dim: #C4913F;
  --teal: #5FA595;
  --teal-bg: #1C2F2B;
}
.stApp { background: var(--paper); }
.block-container { padding-top: 1.5rem !important; padding-bottom: 1.5rem !important; }
html, body, [class*="css"] { font-family: 'Newsreader', Georgia, serif; color: var(--ink); }
h1, h2, h3 { font-family: 'Newsreader', Georgia, serif !important; font-weight: 600 !important; color: var(--ink) !important; }
.mono, code { font-family: 'IBM Plex Mono', monospace !important; }
p, span, label, li { color: var(--ink) !important; }
.masthead { border-bottom: 2px solid var(--brass); padding-bottom: 10px; margin-bottom: 16px; }
.masthead .eyebrow { font-family: 'IBM Plex Mono', monospace; font-size: 0.72rem; color: var(--ink-soft); }
.masthead h1 { font-size: 1.7rem !important; margin: 2px 0 0 !important; }
div[data-testid="stButton"] button, .stButton > button { background-color: var(--paper-raised) !important; color: var(--ink) !important; border: 1px solid var(--rule) !important; border-radius: 4px !important; font-family: 'IBM Plex Mono', monospace !important; font-size: 0.78rem !important; }
div[data-testid="stButton"] button p, .stButton > button p, div[data-testid="stButton"] button div { color: var(--ink) !important; font-family: 'IBM Plex Mono', monospace !important; }
div[data-testid="stButton"] button:hover, .stButton > button:hover { background-color: var(--brass) !important; border-color: var(--brass) !important; }
div[data-testid="stButton"] button:hover p, .stButton > button:hover p { color: var(--paper) !important; }
div[data-testid="stTextInput"] input { background-color: var(--paper-raised) !important; color: var(--ink) !important; border: 1px solid var(--rule) !important; font-family: 'IBM Plex Mono', monospace !important; }
div[data-testid="stTextInput"] input::placeholder { color: var(--ink-soft) !important; opacity: 1 !important; }
div[data-testid="stSelectbox"] div[data-baseweb="select"] { background-color: var(--paper-raised) !important; border-color: var(--rule) !important; }
div[data-testid="stSelectbox"] div[data-baseweb="select"] * { color: var(--ink) !important; }
div[data-testid="stExpander"] summary { background-color: var(--paper-raised) !important; color: var(--ink) !important; border: 1px solid var(--rule) !important; }
div[data-testid="stExpander"] summary p { color: var(--ink) !important; }
div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] { background-color: var(--paper) !important; border: 1px solid var(--rule) !important; border-top: none !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { background-color: var(--paper-raised) !important; border: 1px solid var(--rule) !important; border-radius: 4px; }
.match-card { background: var(--paper-raised); border-left: 3px solid var(--brass); padding: 12px 18px; margin-bottom: 10px; }
.match-card.top { border-left-color: var(--teal); }
.match-card .cluster-id { font-family: 'IBM Plex Mono', monospace; font-size: 1.05rem; font-weight: 600; color: var(--brass-dim); }
.match-card.top .cluster-id { color: var(--teal); }
.match-card .score { font-family: 'IBM Plex Mono', monospace; font-size: 0.8rem; color: var(--ink-soft); }
.sidebar-cluster-stat { font-family: 'IBM Plex Mono', monospace; font-size: 0.82rem; color: var(--ink-soft); }

.badge { font-family: 'IBM Plex Mono', monospace; font-size: 0.72rem; padding: 1px 6px; border: 1px solid var(--rule); border-radius: 3px; color: var(--ink-soft); margin-left: 6px; }
.badge.warn { border-color: var(--brass); color: var(--brass) !important; }
.badge.good { border-color: var(--teal); color: var(--teal) !important; }
.note { color: var(--ink-soft) !important; font-size: 0.9rem; }
mark { background: #3A3320; color: var(--ink); padding: 0 2px; border-radius: 2px; }
mark.high { background: #1C2F2B; border-bottom: 2px solid var(--teal); }
mark.medium { background: #33291A; border-bottom: 2px solid var(--brass); }
mark.low { background: transparent; border-bottom: 1px dotted var(--ink-soft); }
.posting-text { background: var(--paper-raised); border: 1px solid var(--rule); padding: 14px 18px; line-height: 1.6; max-height: 420px; overflow-y: auto; white-space: pre-wrap; }
.bar { display: flex; height: 12px; border-radius: 3px; overflow: hidden; margin: 6px 0 2px; }
.bar span { display: block; height: 100%; }
</style>
"""


def apply_theme():
    st.markdown(FONTS, unsafe_allow_html=True)
    st.markdown(CSS, unsafe_allow_html=True)


def masthead(eyebrow: str, title: str):
    st.markdown(f'<div class="masthead"><div class="eyebrow">{eyebrow}</div><h1>{title}</h1></div>',
                unsafe_allow_html=True)

"""Workforce Taxonomy Engine — demo app.

    streamlit run app.py

Pages live in views/. Everything runs on a laptop from cached embeddings; typing brand-new text
needs Qwen on a GPU (Explorer), otherwise the app says so and offers cached examples.
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

st.set_page_config(page_title="Workforce Taxonomy Engine", page_icon="🧭", layout="wide")

from ui import apply_theme  # noqa: E402

apply_theme()

pages = {
    "Demo": [
        st.Page("views/home.py", title="Overview", icon=":material/home:", default=True),
        st.Page("views/initiative.py", title="Initiative to skills", icon=":material/account_tree:"),
        st.Page("views/posting.py", title="Job posting analyzer", icon=":material/description:"),
        st.Page("views/explorer.py", title="Skill taxonomy", icon=":material/category:"),
    ],
    "Evidence": [
        st.Page("views/results.py", title="Results", icon=":material/insights:"),
    ],
}
st.navigation(pages).run()

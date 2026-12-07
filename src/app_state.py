"""Shared, cached loaders so every page reuses the same engine and data."""
import streamlit as st

from initiative_engine import InitiativeEngine, load_config
from posting_analyzer import PostingAnalyzer
from skill_explorer import SkillExplorer


@st.cache_resource(show_spinner="Loading the config...")
def config():
    return load_config()


@st.cache_resource(show_spinner="Loading taxonomies and embeddings...")
def engine():
    return InitiativeEngine(config())


@st.cache_resource(show_spinner="Loading postings and extracted skills...")
def analyzer():
    return PostingAnalyzer(config())


@st.cache_resource(show_spinner="Loading the skill taxonomy...")
def explorer():
    return SkillExplorer(config())


@st.cache_resource
def domain_colors():
    """One colour per skill domain, shared by every page."""
    from ui import domain_colors as make
    d = explorer().domains()
    return make(d["top_level_domain"].tolist(), set(d.loc[d["requirement"], "top_level_domain"]))

"""Job Posting Analyzer: how skills are extracted from one posting, where they land in the taxonomy,
and what seniority the skill profile suggests. Runs on a laptop (no GPU, no LLM).

Needs outputs/seniority/ from `python src/seniority.py`.
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from initiative_engine import load_config  # noqa: E402
from posting_analyzer import EXTRACTION_STEPS, PostingAnalyzer  # noqa: E402
from ui_theme import apply_theme, masthead  # noqa: E402

st.set_page_config(page_title="Job posting analyzer", layout="wide")
apply_theme()
BAND_COLORS = {"Junior": "#5FA595", "Mid": "#9AA7BD", "Senior": "#D8A85C"}
LEVEL_ORDER = ["All", "Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive",
               "Not stated"]


@st.cache_resource(show_spinner="Loading postings and extracted skills...")
def get_analyzer():
    return PostingAnalyzer(load_config())


try:
    pa = get_analyzer()
except FileNotFoundError as e:
    st.error(f"A required file is missing: {e}")
    st.stop()

masthead("WORKFORCE TAXONOMY ENGINE · JOB POSTING ANALYZER", "From one posting to skills and seniority")
st.write("Pick a posting to see each skill the extractor found and how it found it, where those skills sit in "
         "the taxonomy, and which seniority band the skill profile points to.")

with st.expander("How extraction works (Rule + NLP, version 2.1, no LLM)"):
    for i, (step, what) in enumerate(EXTRACTION_STEPS, 1):
        st.markdown(f"{i}. **{step}**: {what}")

if pa.pred is None:
    st.warning("Seniority results not found. Run `python src/seniority.py` once, then reload this page.")

c1, c2, c3 = st.columns([1, 1, 2])
families = ["All"] + sorted(pa.posts["job_family"].dropna().unique().tolist())
family = c1.selectbox("Job family", families)
level = c2.selectbox("LinkedIn experience level", LEVEL_ORDER)
options = pa.postings(family, level)
if options.empty:
    st.info("No postings match these filters.")
    st.stop()
labels = {r.job_id: f"{r.title} — {r.company_name}" for r in options.itertuples()}
job_id = c3.selectbox("Posting", list(labels), format_func=lambda j: labels[j])
include_low = st.toggle("Also show low-confidence statements (not used by the pipeline)", value=False)

post = pa.posts[pa.posts["job_id"] == job_id].iloc[0]
stats = pa.extraction_stats(job_id)
st.markdown(f"### {post['title']}")
st.caption(f"{post['company_name']}  ·  {post['job_family']}  ·  LinkedIn level: {post['experience_level']}  ·  "
           f"{stats['total']} statements extracted, {stats['kept']} kept (high/medium), "
           f"{stats['mapped']} mapped to a skill topic")

left, right = st.columns([3, 2], gap="large")

with left:
    st.markdown("**Posting text** — highlighted where a skill was extracted")
    st.markdown('<span class="note">'
                '<mark class="high">high: trigger phrase</mark> &nbsp; '
                '<mark class="medium">medium: noun phrase in requirements</mark>'
                + (' &nbsp; <mark class="low">low</mark>' if include_low else "") + "</span>",
                unsafe_allow_html=True)
    st.markdown(f'<div class="posting-text">{pa.highlighted_description(job_id, include_low)}</div>',
                unsafe_allow_html=True)

with right:
    sen = pa.seniority(job_id)
    st.markdown("**Seniority from skills**")
    if sen:
        order = [b for b in ("Junior", "Mid", "Senior") if b in sen["probs"]]
        bars = "".join(f'<span style="width:{sen["probs"][b] * 100:.0f}%;background:{BAND_COLORS[b]}"></span>'
                       for b in order)
        verdict = ""
        if sen["actual_band"]:
            ok = sen["predicted"] == sen["actual_band"]
            verdict = (f'<span class="badge {"good" if ok else "warn"}">'
                       f'{"matches" if ok else "differs from"} LinkedIn: {sen["actual_band"]}</span>')
        st.markdown(f'Predicted band: <b>{sen["predicted"]}</b> {verdict}<div class="bar">{bars}</div>'
                    f'<span class="note">' + " · ".join(f"{b} {sen['probs'][b]:.0%}" for b in order) + "</span>",
                    unsafe_allow_html=True)
        if sen["drivers"]:
            st.markdown("Skills pushing toward this band: " + ", ".join(f"*{n}*" for n, _ in sen["drivers"]))
        st.caption("Cross-validated: this posting was held out when the model that scored it was trained."
                   if sen["cross_validated"] else
                   "LinkedIn gives no level for this posting, so this is a prediction only.")
        st.caption("Bands: Junior = Internship, Entry · Mid = Associate, Mid-Senior · Senior = Director, Executive")
    else:
        st.caption("No seniority result for this posting.")

    st.markdown("**Where the skills sit in the taxonomy**")
    summary = pa.topic_summary(job_id)
    if summary.empty:
        st.caption("None of this posting's kept statements map to a skill topic.")
    for domain, dgrp in summary.groupby("domain", sort=False):
        with st.expander(f"{domain}  ({int(dgrp['statements'].sum())})"):
            for _, r in dgrp.iterrows():
                st.markdown(f"{r['group']} › **{r['skill_topic']}** ({r['statements']})  \n"
                            f'<span class="note">{r["examples"]}</span>', unsafe_allow_html=True)

st.markdown("#### Every extracted statement")
table = pa.statements(job_id, include_low=include_low)[
    ["statement", "how_found", "section", "confidence", "skill_topic", "group", "sentence"]]
st.dataframe(table, hide_index=True,
             column_config={"sentence": st.column_config.TextColumn("source sentence", width="large")})
m1, m2, m3 = st.columns(3)
m1.caption("By method: " + ", ".join(f"{k} {v}" for k, v in stats["by_method"].items()))
m2.caption("By section: " + ", ".join(f"{k} {v}" for k, v in stats["by_section"].items()))
m3.caption("By confidence: " + ", ".join(f"{k} {v}" for k, v in stats["by_confidence"].items()))

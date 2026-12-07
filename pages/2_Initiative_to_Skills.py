"""Initiative -> tasks -> skills (Sprint 6 demo page).

Streamlit picks this up automatically as a page next to app.py:
    streamlit run app.py
Cached example initiatives work on a laptop; new text needs a GPU node (or run precompute first).
"""
import html
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from initiative_engine import InitiativeEngine, MissingEmbedding, load_config  # noqa: E402
from ui_theme import apply_theme, masthead  # noqa: E402

st.set_page_config(page_title="Initiative to skills", layout="wide")
apply_theme()

BAND_COLORS = {"Junior": "#5FA595", "Mid": "#9AA7BD", "Senior": "#D8A85C"}


@st.cache_resource(show_spinner="Loading taxonomies and embeddings...")
def get_engine():
    return InitiativeEngine(load_config())


try:
    eng = get_engine()
except FileNotFoundError as e:
    st.error(f"A required file is missing: {e}")
    st.stop()

cfg = eng.cfg
gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
examples = list(dict.fromkeys(cfg.get("demo_initiatives", []) + gold["initiative_name"].tolist()))
gpu = eng.embedder.gpu_available()

# ---------------- sidebar
with st.sidebar:
    st.header("Settings")
    use_llm = st.toggle("Break the initiative into tasks with the LLM", value=cfg["llm"]["enabled"])
    dedupe = st.toggle("Hide near-duplicate skills", value=cfg["scoring"].get("dedupe_threshold") is not None)
    top_tasks = st.slider("Tasks to show", 3, 10, cfg["scoring"]["top_tasks"])
    top_skills = st.slider("Skills to show", 3, 15, cfg["scoring"]["top_skills"])
    alpha = st.slider("Weight on direct initiative-skill match", 0.0, 1.0, float(cfg["scoring"]["alpha"]), 0.05,
                      help="0 = skills come only through the matched tasks; 1 = only direct similarity")
    st.caption(f"{len(eng.tasks)} tasks (Section A) · {len(eng.skills)} skill topics (ours)")
    st.caption(f"Weak-match threshold {eng.weak_task_score:.3f} ({eng.weak_source})")
    st.caption(f"Hierarchy: {eng.hierarchy_source}")
    st.caption("GPU available: new text can be embedded live" if gpu
               else "No GPU: pick an example, or run on an Explorer GPU node to type your own")

# ---------------- input
masthead("WORKFORCE TAXONOMY ENGINE · INITIATIVE TO TASKS TO SKILLS", "What does this initiative take?")
st.write("Describe a business initiative. You get the work tasks it involves and the skills needed to do them, "
         "each backed by real job-posting text.")

mode = st.radio("Input", ["Pick an example", "Type my own"], horizontal=True,
                index=0 if not gpu else 1, label_visibility="collapsed")
if mode == "Pick an example":
    initiative = st.selectbox("Example initiative", examples)
else:
    initiative = st.text_area("Initiative", placeholder="e.g. Launch a cybersecurity awareness program for all staff",
                              height=90)

if not st.button("Find tasks and skills", type="primary") or not initiative.strip():
    st.stop()

try:
    with st.spinner("Matching..."):
        res = eng.run(initiative, use_llm=use_llm, top_tasks=top_tasks, top_skills=top_skills,
                      alpha=alpha, dedupe=dedupe)
except MissingEmbedding:
    st.error("This text hasn't been embedded yet and no GPU is available. Pick an example, or add the text to "
             "demo_initiatives in config.yaml and run `python src/precompute.py --decompose --embed` on a GPU node.")
    st.stop()

if res["llm_error"]:
    st.warning(f"LLM step skipped ({res['llm_error'][:120]}). Results use the initiative text alone.")

if res["weak_match"]:
    st.warning(f"Weak task match: the best task scores {res['top_task_score']:.3f}, below the "
               f"{res['weak_threshold']:.3f} threshold. Section A's tasks come from federal job families "
               "(healthcare, HR and management, equipment and IT, legal and investigation, finance and "
               "compliance), so this initiative is probably outside their coverage. Skills below are still "
               "matched directly to the initiative.")

if res["phrases"]:
    with st.expander(f"The initiative broken into {len(res['phrases'])} task phrases", expanded=True):
        for p in res["phrases"]:
            st.markdown(f"- {p}")

sen = res.get("seniority")
if sen:
    order = [b for b in ("Junior", "Mid", "Senior") if b in sen]
    bars = "".join(f'<span style="width:{sen[b] * 100:.0f}%;background:{BAND_COLORS[b]}"></span>' for b in order)
    label = " · ".join(f"{b} {sen[b]:.0%}" for b in order)
    top_band = max(sen, key=sen.get)
    st.markdown(f"**Seniority profile of these skills:** mostly {top_band.lower()}-level "
                f'<div class="bar">{bars}</div><span class="note">{label} — estimate from a model trained on '
                "337 LinkedIn postings (see the Job Posting Analyzer page)</span>", unsafe_allow_html=True)

left, right = st.columns(2, gap="large")

with left:
    st.subheader("Tasks involved")
    for _, t in res["tasks"].iterrows():
        with st.expander(f"{t.task}  ({t.score:.3f})"):
            st.caption(f"{t.area} › {t.group}  ·  {t['size']} statements  ·  {t.status}")
            if isinstance(t.description, str) and t.description:
                st.write(t.description)
            st.markdown("**From real postings**")
            for ev in t.evidence:
                src = " — ".join(str(ev[c]) for c in ("posting_title", "agency") if c in ev)
                st.markdown(f"> {html.escape(str(ev['text']))}  \n<small>{html.escape(src)}</small>",
                            unsafe_allow_html=True)

with right:
    st.subheader("Skills needed")
    for _, s in res["skills"].iterrows():
        flags = []
        if s.status not in ("", "keep"):
            flags.append(str(s.status).replace("_", " "))
        if s.low_support:
            flags.append(f"thin topic: {s['size']} statements")
        with st.expander(f"{s.skill}  ({s.score:.3f})"):
            st.caption(f"{s.domain} › {s.group}  ·  {s['size']} statements" +
                       ("  ·  " + " · ".join(flags) if flags else ""))
            st.write(f"Direct match {s.direct:.3f} · through tasks {s.via_tasks:.3f} · "
                     f"strongest link: *{s.linked_task}*")
            if s.esco_nearest:
                st.markdown(f"**Closest ESCO skills:** {html.escape(str(s.esco_nearest))}")
            st.markdown("**From real postings**")
            for ev in s.evidence:
                st.markdown(f"> {html.escape(str(ev['text']))}")
    if res["hidden_duplicates"]:
        st.caption("Hidden as near-duplicates: " +
                   "; ".join(f"{a} (like {b})" for a, b in res["hidden_duplicates"]))

with st.expander("Score table"):
    show = res["skills"][["skill", "group", "domain", "score", "direct", "via_tasks", "linked_task", "esco_nearest"]]
    st.dataframe(show, hide_index=True)
    st.download_button("Download skills as CSV", show.to_csv(index=False), "initiative_skills.csv", "text/csv")

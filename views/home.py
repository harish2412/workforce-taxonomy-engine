"""Overview: what the system does, how it works, and where to try it."""
from pathlib import Path

import pandas as pd
import streamlit as st

import app_state
from ui import INDIGO, ROSE, RUST, SKY, TEAL, hero, link_tiles, pipeline, section, stats_row

ROOT = Path(__file__).resolve().parents[1]
eng, ex, pa, cfg = app_state.engine(), app_state.explorer(), app_state.analyzer(), app_state.config()

hero("Workforce Taxonomy Engine",
     "We turn job postings into a hierarchy of skills, link it to a hierarchy of tasks, and use both to answer a "
     "practical question: for a business initiative, what work is involved and which skills does it take?")

stats_row([
    (f"{len(pa.posts):,}", "job postings", TEAL, "postings"),
    (f"{int((ex.statements['topic'] >= 0).sum()):,}", "skill statements in topics", TEAL, "statements"),
    (f"{len(ex.tax)}", "skill topics", INDIGO, "topics"),
    (f"{ex.tax['top_level_domain'].nunique()} and {ex.tax['parent_group'].nunique()}", "domains and groups", INDIGO,
     "layers"),
    (f"{len(eng.tasks)}", "task topics from the same postings", RUST, "tasks"),
])

section("How it works")
pipeline([
    ("Collect", "400 LinkedIn postings, 19 job families; ESCO and O*NET as references.", "Data", "collect"),
    ("Extract", "Gemini finds skills, Claude finds duties, each with an exact quote.", "Data", "extract"),
    ("Embed and cluster", f"Qwen3-Embedding-8B and Leiden: {len(ex.tax)} skill and {len(eng.tasks)} task topics.",
     "Modelling", "cluster"),
    ("Name and organise", "Claude names topics and builds the hierarchy; a second model reviews it.", "Modelling",
     "organise"),
    ("Check against standards", "Nearest ESCO skill and O*NET task for every statement.", "Modelling", "check"),
    ("Link tasks and skills", "Same-posting co-occurrence plus similarity in one vector space.", "Application",
     "link"),
    ("Answer initiatives", "Tasks and skills, backed by posting text.", "Application", "answer"),
])

section("Try it")
link_tiles([
    ("Initiative to skills", "Describe a business initiative and get the tasks it involves and the skills it "
     "takes, with evidence from real postings.", "initiative", RUST, "target", "Try an initiative"),
    ("Job posting analyzer", "Open any posting to see how each skill was extracted, where it sits in the "
     "taxonomy, and the seniority it suggests.", "posting", TEAL, "ladder", "Analyse a posting"),
    ("Skill taxonomy", "Browse the domains, groups and topics, check each topic against ESCO, or search a "
     "skill phrase.", "explorer", INDIGO, "layers", "Browse the taxonomy"),
])
st.caption("Or use the menu on the left.")

facts = []
gold = ROOT / "outputs/eval/gold_eval_summary.csv"
if gold.exists():
    gd = pd.read_csv(gold)
    pick = gd[(gd["alpha"] == cfg["scoring"]["alpha"]) & (gd["llm_decomposition"] == bool(cfg["llm"]["enabled"]))]
    if "dedupe" in gd:
        pick = pick[pick["dedupe"]]
    g = (pick if len(pick) else gd).iloc[0]
    facts += [(f"{g['task_hit@1']:.0%}", "of gold initiatives get the right task first", RUST, "target"),
              (f"{g['skill_R@5']:.0%}", "of expected skills appear in the top five", RUST, "check")]
sen = ROOT / "outputs/seniority/summary.csv"
if sen.exists():
    s = pd.read_csv(sen).set_index("model")
    if "Skills only (Junior vs Senior)" in s.index:
        facts.append((f"{s.loc['Skills only (Junior vs Senior)', 'accuracy']:.0%}",
                      "accuracy telling junior from senior roles by skills alone", ROSE, "ladder"))
esco = ROOT / "outputs/skill_leiden/esco_eval_leiden.csv"
if esco.exists():
    e = pd.read_csv(esco)
    cov = (e["coverage_0.7"] * e["size"]).sum() / e["size"].sum()
    facts.append((f"{cov:.0%}", "of skill statements have a close ESCO match", SKY, "check"))
if facts:
    section("Headline results")
    stats_row(facts)
    st.caption("Details, method and caveats are on the Results page.")

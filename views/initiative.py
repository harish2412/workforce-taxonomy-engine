"""Initiative -> tasks -> skills."""
from pathlib import Path

import pandas as pd
import streamlit as st

import app_state
from initiative_engine import MissingEmbedding
from ui import (INDIGO, SAFFRON, TEAL, badge, card, esc, evidence_html, header, html_block, result_card, score_bar, tile_head,
                section, seniority_html)

ROOT = Path(__file__).resolve().parents[1]
eng = app_state.engine()
colors = app_state.domain_colors()
cfg = eng.cfg
gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
demo = cfg.get("demo_initiatives", [])
examples = list(dict.fromkeys(demo + gold["initiative_name"].astype(str).tolist()))
gpu = eng.embedder.gpu_available()

header("Initiative to skills",
       "Describe a business initiative. We find the work tasks it involves and the skills needed to carry them "
       "out, each backed by text from real job postings.")

with st.container(border=True):
    mode = st.radio("Input", ["Choose an example", "Write my own"], horizontal=True,
                    index=1 if gpu else 0, label_visibility="collapsed")
    if mode == "Choose an example":
        initiative = st.selectbox("Initiative", examples, label_visibility="collapsed",
                                  format_func=lambda x: ("★ " if x in demo else "") + x)
        st.caption("★ marks the demo initiatives; the others come from the 30-initiative gold set.")
    else:
        initiative = st.text_area("Initiative", height=80, label_visibility="collapsed",
                                  placeholder="For example: launch a cybersecurity awareness program for all staff")
        if not gpu:
            st.caption("New text needs the embedding model on a GPU. On this machine, only examples work.")
    with st.expander("Settings"):
        c1, c2 = st.columns(2)
        use_llm = c1.toggle("Break the initiative into task phrases with Claude", value=bool(cfg["llm"]["enabled"]),
                            help="Off by default: it did not improve accuracy on the gold set (see Results).")
        dedupe = c2.toggle("Hide near-duplicate skills", value=cfg["scoring"].get("dedupe_threshold") is not None)
        alpha = c1.slider("Weight on direct initiative-to-skill match", 0.0, 1.0, float(cfg["scoring"]["alpha"]), 0.05,
                          help="0 means skills come only through the matched tasks; 1 means direct similarity only.")
        top_tasks = c2.slider("Tasks to show", 3, 10, cfg["scoring"]["top_tasks"])
        top_skills = c2.slider("Skills to show", 3, 15, cfg["scoring"]["top_skills"])
    if st.button("Find tasks and skills", type="primary"):
        st.session_state["initiative_query"] = (initiative, use_llm, dedupe, alpha, top_tasks, top_skills)

query = st.session_state.get("initiative_query")
if not query or not query[0].strip():
    st.stop()
initiative, use_llm, dedupe, alpha, top_tasks, top_skills = query
try:
    with st.spinner("Matching tasks and skills..."):
        res = eng.run(initiative, use_llm=use_llm, top_tasks=top_tasks, top_skills=top_skills, alpha=alpha,
                      dedupe=dedupe)
except MissingEmbedding:
    st.error("This text hasn't been embedded and there's no GPU here. Choose an example, or add the text to "
             "demo_initiatives in config.yaml and run the precompute job on Explorer.")
    st.stop()

st.markdown(f"### {esc(initiative)}")
if res["llm_error"]:
    st.warning("The Claude step was skipped, so results use the initiative text alone.")

# Coverage status, the same rule the test set is scored with (src/evaluate_test_queries.py): count the top-5 tasks
# at or above the weak-match threshold. 0 -> outside what the postings cover, 1 -> partly covered, 2+ -> supported.
n_strong = int((res["tasks"]["score"].head(5) >= res["weak_threshold"]).sum())
STATUS = {"supported": ("supported", TEAL, "two or more of the top tasks are strong matches"),
          "partial": ("partly covered", SAFFRON, "only one of the top tasks is a strong match"),
          "out_of_scope": ("outside our postings", SAFFRON, "none of the top tasks is a strong match")}
status = "out_of_scope" if n_strong == 0 else "partial" if n_strong == 1 else "supported"
label, color, why = STATUS[status]

s1, s2, s3 = st.columns(3)
with s1:
    html_block(card(tile_head("target", TEAL, "Best task match") + score_bar(res["top_task_score"], TEAL)
                    + badge(label, color) + f'<div class="meta">{why} (score ≥ {res["weak_threshold"]:.3f})</div>'))
with s2:
    sen = res.get("seniority")
    if sen:
        top_band = max(sen, key=sen.get)
        html_block(card(tile_head("ladder", INDIGO, f"These skills look mostly <b>{top_band.lower()}-level</b>")
                        + seniority_html(sen)))
with s3:
    hidden = len(res["hidden_duplicates"])
    html_block(card(tile_head("layers", INDIGO, "Returned") + f'<div class="big">{len(res["tasks"])} tasks, '
                    f'{len(res["skills"])} skills</div>'
                    + (f'<div class="meta">{hidden} near-duplicate skill{"s" if hidden != 1 else ""} hidden</div>'
                       if hidden else "")))

if status == "out_of_scope":
    st.info(f"The best task scores {res['top_task_score']:.3f}, below the {res['weak_threshold']:.3f} threshold. "
            "The tasks come from the duties in our 400 LinkedIn postings, so this initiative is probably outside "
            "the work they describe. Skills are still matched directly to the initiative, but treat them with care.")
elif status == "partial":
    st.info("Only one of the top tasks is a strong match, so the postings cover part of this initiative. "
            "Check the lower-ranked tasks and skills before relying on them.")
if res["phrases"]:
    html_block('<div class="wte"><div class="label">Claude broke it into these task phrases</div>'
               + "".join(badge(p, INDIGO) for p in res["phrases"]) + "</div>")

left, right = st.columns(2, gap="large")
with left:
    section("Tasks involved", TEAL)
    for i, t in res["tasks"].iterrows():
        desc = f'<div class="desc">{esc(t["description"])}</div>' if isinstance(t["description"], str) else ""
        body = (desc + f'<div class="facts"><span><b>{t["size"]}</b> duty statements from the job postings</span></div>'
                + evidence_html(t["evidence"]))
        html_block(result_card(i + 1, t["task"], [t["area"], t["group"]], TEAL, t["score"], body))
with right:
    section("Skills needed", INDIGO)
    for i, s in res["skills"].iterrows():
        col = colors.get(s["domain"], INDIGO)
        tags = ""
        if s["status"] and s["status"] != "keep":
            tags += badge(str(s["status"]).replace("_", " "), SAFFRON)
        if s["low_support"]:
            tags += badge(f"thin topic, {s['size']} statements", SAFFRON)
        esco = (f'<div class="meta">Closest ESCO skills: <b>{esc(s["esco_nearest"])}</b></div>'
                if s["esco_nearest"] else "")
        body = (f'<div class="facts"><span>Direct match <b>{s["direct"]:.3f}</b></span>'
                f'<span>Through tasks <b>{s["via_tasks"]:.3f}</b></span></div>'
                f'<div class="meta">Strongest link: <b>{esc(s["linked_task"])}</b></div>{esco}'
                + evidence_html(s["evidence"]))
        html_block(result_card(i + 1, s["skill"], [s["domain"], s["group"]], col, s["score"], body,
                               f'<div>{tags}</div>' if tags else ""))
    if res["hidden_duplicates"]:
        st.caption("Hidden as near-duplicates: " + "; ".join(f"{a} (similar to {b})" for a, b in res["hidden_duplicates"]))

with st.expander("Score table and download"):
    table = res["skills"][["skill", "group", "domain", "score", "direct", "via_tasks", "linked_task", "esco_nearest"]]
    st.dataframe(table, hide_index=True)
    st.download_button("Download skills as CSV", table.to_csv(index=False), "initiative_skills.csv", "text/csv")
    st.caption(f"Skill score = {alpha:.2f} × direct similarity + {1 - alpha:.2f} × similarity through the matched "
               f"tasks. Weak-match threshold {eng.weak_task_score:.3f} ({eng.weak_source}).")

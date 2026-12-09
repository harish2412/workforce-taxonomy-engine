"""Job posting analyzer: extraction evidence, taxonomy placement and seniority for one posting."""
import streamlit as st

import app_state
from posting_analyzer import EXTRACTION_STEPS, highlight_text, live_extract
from ui import (INDIGO, SAFFRON, TEAL, badge, card, esc, header, html_block, path_html, pipeline, section,
                seniority_html, stats_row, tile_head)

pa = app_state.analyzer()
colors = app_state.domain_colors()
LEVELS = ["All", "Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive", "Not stated"]

header("Job posting analyzer",
       "Pick a posting to see every skill our extractor found and how it found it, where those skills sit in "
       "the taxonomy, and which seniority level the skill profile points to.")

with st.container(border=True):
    c1, c2, c3 = st.columns([1, 1, 2])
    family = c1.selectbox("Job family", ["All"] + sorted(pa.posts["job_family"].dropna().unique().tolist()))
    level = c2.selectbox("LinkedIn experience level", LEVELS)
    options = pa.postings(family, level)
    if options.empty:
        st.info("No postings match these filters.")
        st.stop()
    labels = {r.job_id: f"{r.title} at {r.company_name}" for r in options.itertuples()}
    job_id = c3.selectbox(f"Posting ({len(labels)} match)", list(labels), format_func=lambda j: labels[j])

post = pa.posts[pa.posts["job_id"] == job_id].iloc[0]
stats = pa.extraction_stats(job_id)
sen = pa.seniority(job_id)

st.markdown(f"### {esc(post['title'])}")
html_block('<div class="wte"><div class="meta">' + esc(post["company_name"]) + "</div>"
           + badge(post["job_family"]) + badge(f"LinkedIn level: {post['experience_level']}", INDIGO) + "</div>")
stats_row([(stats["total"], "statements the extractor found", TEAL, "extract"),
           (stats["kept"], "kept (high and medium confidence)", TEAL, "check"),
           (stats["mapped"], "mapped to skill topics", INDIGO, "topics"),
           (sen["predicted"] if sen else "n/a", "predicted seniority from skills", INDIGO, "ladder")])

left, right = st.columns([3, 2], gap="large")

with right:
    section("Seniority from skills", INDIGO)
    if sen:
        verdict = ""
        if sen["actual_band"]:
            ok = sen["predicted"] == sen["actual_band"]
            verdict = badge(("Matches" if ok else "Differs from") + f" LinkedIn ({sen['actual_band']})",
                            TEAL if ok else SAFFRON)
        drivers = (f'<div class="desc">Skills pushing toward this level: <b>'
                   + esc(", ".join(n for n, _ in sen["drivers"])) + "</b></div>") if sen["drivers"] else ""
        note = ("This posting was held out when the model that scored it was trained."
                if sen["cross_validated"] else "LinkedIn gives no level for this posting, so this is a prediction only.")
        html_block(card(tile_head("ladder", INDIGO, "Predicted level") + f'<div class="big">{esc(sen["predicted"])}</div>'
                        f'{verdict}{seniority_html(sen["probs"])}{drivers}<div class="note">{note} Junior means '
                        'internship and entry level, Mid means associate and mid-senior, Senior means director '
                        'and executive.</div>', INDIGO))
    else:
        st.caption("Run `python src/seniority.py` to add seniority predictions.")

    section("Where the skills sit", TEAL)
    summary = pa.topic_summary(job_id)
    if summary.empty:
        st.caption("None of the kept statements map to a skill topic.")
    for domain, d in summary.groupby("domain", sort=False):
        col = colors.get(domain, INDIGO)
        rows = "".join(f'<div class="desc"><b>{esc(r["skill_topic"])}</b> <span class="meta">in '
                       f'{esc(r["group"])}</span><br><span class="note">{esc(r["examples"])}</span></div>'
                       for _, r in d.iterrows())
        html_block(card(path_html([domain], col) + rows, col))

with left:
    options_m = (["Gemini", "Rule + NLP", "Compare both"] if pa.has_gemini(job_id) else ["Rule + NLP"])
    c_m, c_low = st.columns([2, 3])
    choice = c_m.radio("Extractor", options_m, horizontal=True)
    include_low = c_low.toggle("Include low-confidence statements (the pipeline drops these)", value=False)
    if not pa.has_gemini():
        st.caption("Gemini results appear here after running `python src/gemini_extraction.py`.")
    method = "gemini" if choice == "Gemini" else "rule"
    tab_text, tab_table, tab_how, tab_live = st.tabs(["Posting with skills highlighted", "Every extracted statement",
                                                      "How extraction works", "Try a new posting"])
    with tab_text:
        if choice == "Compare both":
            cmp = pa.compare(job_id)
            cc1, cc2, cc3 = st.columns(3)
            for col, key, label, color in ((cc1, "both", "Found by both", TEAL),
                                           (cc2, "rule_only", "Rule + NLP only", INDIGO),
                                           (cc3, "gemini_only", "Gemini only", SAFFRON)):
                with col:
                    html_block(card(f'<div class="label">{label}</div><div class="big">{len(cmp[key])}</div>'
                                    + "".join(badge(x) for x in cmp[key][:60]), color))
            st.caption(f"Kept statements: Rule + NLP {cmp['n_rule']}, Gemini {cmp['n_gemini']}. Two statements "
                       "count as the same skill when their words match closely.")
        else:
            legend = ('<span><mark>high</mark> trigger phrase</span><span><mark class="medium">medium</mark> '
                      'noun phrase in requirements</span>') if method == "rule" else (
                      '<span><mark>high</mark> exact evidence, required or preferred</span>'
                      '<span><mark class="medium">medium</mark> evidence found elsewhere</span>')
            html_block('<div class="wte"><div class="legend">' + legend
                       + ('<span><mark class="low">low</mark> weaker evidence</span>' if include_low else "")
                       + "</div></div>")
            html_block(f'<div class="wte posting">{pa.highlighted_description(job_id, include_low, method)}</div>')
    with tab_table:
        m = "rule" if choice == "Rule + NLP" else "gemini"
        table = pa.statements(job_id, include_low=include_low, method=m)
        cols = ["statement", "how_found", "section", "confidence", "kind", "skill_topic", "group", "sentence"]
        st.dataframe(table[[c for c in cols if c in table.columns]], hide_index=True,
                     column_config={"statement": "skill statement", "how_found": "found by",
                                    "skill_topic": "skill topic",
                                    "sentence": st.column_config.TextColumn("source sentence", width="large")})
        if choice == "Compare both":
            st.caption("Showing Gemini statements; pick Rule + NLP above to see its table.")
    with tab_how:
        st.markdown("**Gemini v3, skills only** (`src/gemini_extraction.py`), the extractor the final taxonomy is "
                    "built on: the model labels everything it finds as skill, task, requirement or other, with an "
                    "exact quote. Only skills are kept here; duties go to the task taxonomy "
                    "(`src/task_extraction.py`) and requirements are conditions, not capabilities. Each quote is searched for in "
                    "the posting, and rules then remove duty phrasing, degrees, years, schedules, pay, the job "
                    "title and duplicates. Kept: high confidence when quoted from requirements or marked required "
                    "or preferred, medium otherwise.")
        st.markdown("**Rule + NLP v2.1** (no LLM), the original extractor, kept for comparison: every skill traces "
                    "back to a rule.")
        pipeline(EXTRACTION_STEPS, cols=4, color=TEAL)
        st.caption("On the 100-posting golden set, Gemini v3 scores semantic F1 0.967 against 0.871 for Rule + NLP; "
                   "the Results page has the full comparison. Rule + NLP statements show a skill topic only where "
                   "Gemini extracted the same text, because the taxonomy is built on Gemini's statements.")
    with tab_live:
        st.caption("Paste any job posting. Gemini extracts its skills live; tasks and requirements are left out, "
                   "and every skill's quote is checked against the text. Needs internet and the API key; no GPU.")
        live_title = st.text_input("Job title", key="live_title")
        live_text = st.text_area("Posting text", height=200, key="live_text")
        if st.button("Extract skills with Gemini", key="live_go") and live_text.strip():
            try:
                with st.spinner("Asking Gemini..."):
                    live, left_out = live_extract(app_state.config(), live_title, live_text)
            except Exception as e:
                st.error(f"Gemini call failed: {str(e)[:200]}")
            else:
                reasons = left_out["reason"].astype(str)
                stats_row([(len(live), "skills kept", SAFFRON, "extract"),
                           (int(reasons.str.startswith("task").sum()), "tasks left out", TEAL, "tasks"),
                           (int(reasons.str.startswith("requirement").sum()), "requirements left out", INDIGO,
                            "layers"),
                           (int((~reasons.str.startswith(("task", "requirement"))).sum()), "other items left out",
                            INDIGO, "check")])
                if live.empty:
                    st.info("No skills found in this text.")
                else:
                    html_block('<div class="wte posting">'
                               + highlight_text(live_text, list(zip(live["raw_span"], live["confidence"]))) + "</div>")
                    st.dataframe(live[["statement", "category", "level", "section", "confidence", "raw_span"]],
                                 hide_index=True, column_config={"statement": "skill", "raw_span": "evidence"})
                if not left_out.empty:
                    with st.expander(f"Left out ({len(left_out)}): tasks, requirements and anything unverified"):
                        st.dataframe(left_out[["item", "reason", "evidence"]], hide_index=True)

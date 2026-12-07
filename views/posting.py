"""Job posting analyzer: extraction evidence, taxonomy placement and seniority for one posting."""
import streamlit as st

import app_state
from posting_analyzer import EXTRACTION_STEPS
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
    include_low = st.toggle("Include low-confidence statements (the pipeline drops these)", value=False)
    tab_text, tab_table, tab_how = st.tabs(["Posting with skills highlighted", "Every extracted statement",
                                            "How extraction works"])
    with tab_text:
        html_block('<div class="wte"><div class="legend"><span><mark>high</mark> trigger phrase</span>'
                   '<span><mark class="medium">medium</mark> noun phrase in requirements</span>'
                   + ('<span><mark class="low">low</mark> other noun phrase</span>' if include_low else "")
                   + "</div></div>")
        html_block(f'<div class="wte posting">{pa.highlighted_description(job_id, include_low)}</div>')
    with tab_table:
        table = pa.statements(job_id, include_low=include_low)[
            ["statement", "how_found", "section", "confidence", "skill_topic", "group", "sentence"]]
        st.dataframe(table, hide_index=True,
                     column_config={"statement": "skill statement", "how_found": "found by",
                                    "skill_topic": "skill topic",
                                    "sentence": st.column_config.TextColumn("source sentence", width="large")})
        st.caption("By method: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in stats["by_method"].items())
                   + ". By section: " + ", ".join(f"{k} {v}" for k, v in stats["by_section"].items()) + ".")
    with tab_how:
        pipeline(EXTRACTION_STEPS, cols=4, color=TEAL)
        st.caption("Rule + NLP extractor, version 2.1. No LLM is used, so every skill traces back to a rule. "
                   "On the 100-posting golden set it reached 80.6% precision and 65.7% recall with semantic matching.")

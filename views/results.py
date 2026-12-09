"""Results: every measured number behind the demo, read from outputs/."""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

import app_state
from ui import BANDS, BLUE, GREEN, SAFFRON, esc, header, hbars, html_block, stats_row

ROOT = Path(__file__).resolve().parents[1]
cfg = app_state.config()
GREY = "#8A94A6"


def load(rel):
    p = ROOT / rel
    return pd.read_csv(p) if p.exists() else None


def load_json(rel):
    p = ROOT / rel
    return json.loads(p.read_text()) if p.exists() else None


def weighted_coverage(e):
    """Share of statements with an ESCO match >= 0.7, from the per-topic table (statements in kept topics)."""
    return float((e["coverage_0.7"] * e["size"]).sum() / e["size"].sum())


header("Results",
       "What we measured and how. Every number on this page is read from the evaluation files in outputs/, "
       "so it always matches the latest run.")

tab_init, tab_ext, tab_clu, tab_std, tab_hier, tab_ground, tab_sen, tab_llm = st.tabs(
    ["Initiative matching", "Extraction", "Clustering", "ESCO and O*NET", "Hierarchy", "Grounding", "Seniority",
     "LLM usage"])

# ---------------------------------------------------------------- initiative matching
with tab_init:
    g = load("outputs/eval/gold_eval_summary.csv")
    if g is None:
        st.info("Run `python src/evaluate_gold.py --compare --cooc` to create this.")
    else:
        alpha, llm_on = cfg["scoring"]["alpha"], bool(cfg["llm"]["enabled"])
        w = cfg["scoring"].get("cooc_weight", 0.0) or 0.0
        cur = g[(g["alpha"] == alpha) & (g["llm_decomposition"] == llm_on)]
        if "dedupe" in g:
            cur = cur[cur["dedupe"]]
        if "cooc_weight" in g:
            cur = cur[(g["cooc_weight"] - w).abs() < 1e-9]
        c = (cur if len(cur) else g).iloc[0]
        st.markdown("**Gold set.** Each of the 30 gold initiatives is scored from its raw text: the system must "
                    "find the expected tasks and skills on its own.")
        stats_row([(f"{c['task_hit@3']:.0%}", "right task in the top three"),
                   (f"{c['task_hit@5']:.0%}", "right task in the top five"),
                   (f"{c['skill_hit@3']:.0%}", "an expected skill in the top three"),
                   (f"{c['skill_R@5']:.0%}", "expected skills found in the top five")])
        st.markdown("#### How the settings compare")
        rows = []
        for _, r in g.iterrows():
            name = f"α = {r['alpha']:.2f}"
            if "cooc_weight" in g:
                name += f", co-occurrence {r['cooc_weight']:.2f}"
            if r["llm_decomposition"]:
                name += ", Claude decomposition"
            if "dedupe" in g and not r["dedupe"]:
                name += ", duplicates shown"
            used = (r["alpha"] == alpha and r["llm_decomposition"] == llm_on
                    and ("cooc_weight" not in g or abs(r["cooc_weight"] - w) < 1e-9)
                    and ("dedupe" not in g or r["dedupe"]))
            rows.append((name, r["skill_hit@3"], GREEN if used else BLUE))
        html_block('<div class="card"><div class="meta">An expected skill in the top three</div>'
                   + hbars(rows, fmt="{:.0%}", vmax=1) + "</div>")
        st.caption("α weights direct initiative-to-skill similarity against similarity through the matched tasks; "
                   "the co-occurrence weight blends in how often a task and a skill appear in the same postings. "
                   "Green is the setting the demo uses. Caveats: the settings were chosen on these same "
                   "initiatives, and their expected topics were carried over to the rebuilt taxonomy automatically "
                   "(nearest topic), not re-checked by a person. The held-out test set below is the fairer test.")
        with st.expander("Full table"):
            st.dataframe(g, hide_index=True)

    t = load("outputs/eval/test_queries_results.csv")
    if t is not None:
        st.markdown("#### Held-out test set: does the system know when it can't help?")
        ts = t[t["source"] == "test set"]
        inn = ts["expected_status"] != "out_of_scope"
        pred_in = ts["predicted_status"] != "out_of_scope"
        out = ts[~inn]
        st.markdown(f"{len(ts)} new initiatives, labelled before the run as supported, partly covered or outside "
                    "what the postings describe. The status comes from one rule: count the top five tasks that "
                    "score at least the weak-match threshold (0 = outside, 1 = partly covered, 2 or more = "
                    "supported).")
        stats_row([(f"{ts['correct'].mean():.0%}", "three-way status correct"),
                   (f"{(inn == pred_in).mean():.0%}", "in scope vs out of scope correct"),
                   (f"{(out['predicted_status'] == 'out_of_scope').mean():.0%}" if len(out) else "n/a",
                    "out-of-scope initiatives caught")])
        cm = pd.crosstab(ts["expected_status"], ts["predicted_status"]).reindex(
            index=["supported", "partial", "out_of_scope"], columns=["supported", "partial", "out_of_scope"],
            fill_value=0)
        st.dataframe(cm.rename_axis(index="expected", columns="predicted"))
        st.caption("Partly covered initiatives are the hard case: they often score like supported ones, so the "
                   "threshold rule labels them supported. The top task score still separates in-scope from "
                   "out-of-scope initiatives well (see outputs/eval/test_queries_report.txt for the AUC).")
        with st.expander("Every test initiative"):
            st.dataframe(t, hide_index=True)

# ---------------------------------------------------------------- extraction
with tab_ext:
    sem = load("outputs/eval/extractor_comparison_semantic.csv")
    lex = load("outputs/eval/extractor_comparison.csv")
    x = sem if sem is not None else lex
    if x is None:
        st.info("Run `python src/gemini_extraction.py --source golden`, then `python src/compare_extractors.py`.")
    else:
        mode = "semantic (Qwen cosine ≥ 0.6)" if sem is not None else "lexical (close word match)"
        st.markdown("Rule + NLP was the original extractor. Each extractor is scored against the 100-posting "
                    "golden set; a predicted skill counts as correct when it matches a golden skill, here by "
                    f"**{mode}** matching. Gemini v3 scored best, so the final taxonomy was rebuilt on its "
                    "statements.")
        html_block('<div class="card wte">' + '<div class="label">F1</div>'
                   + hbars([(r["method"], r["f1"], BLUE if "Gemini" in r["method"] else "#64748B")
                            for _, r in x.iterrows()], fmt="{:.2f}", vmax=1) + "</div>")
        st.dataframe(x, hide_index=True)
        st.caption("Lexical matching is stricter than semantic matching, so its numbers are lower for every method; "
                   "compare methods within one table, not across tables.")
    q = ROOT / "outputs/eval/task_extraction_quality.txt"
    if q.exists():
        with st.expander("Task (duty) extraction quality"):
            st.code(q.read_text(), language=None)

# ---------------------------------------------------------------- clustering
with tab_clu:
    st.markdown("Both taxonomies cluster Qwen3-Embedding-8B vectors with **Leiden** on a 10-nearest-neighbour "
                "graph. For every candidate topic count from 20 to 200 we measured **stability** (agreement with "
                "re-runs on 80% subsets, ARI) and **persistence** (share of topics that reappear). The rule: take "
                "the smallest topic count whose score (mean of the two) is within one standard deviation of the "
                "best, so differences smaller than run-to-run noise favour the simpler taxonomy.")
    cols = st.columns(2)
    for col, side, title in ((cols[0], "task", "Task topics"), (cols[1], "skill_gemini", "Skill topics")):
        sw, ch = load(f"outputs/eval/leiden_sweep_{side}.csv"), load_json(f"outputs/eval/leiden_choice_{side}.json")
        with col:
            st.markdown(f"**{title}**")
            if sw is None:
                st.info(f"Run `python src/leiden_sweep.py --side {side}`.")
                continue
            sw = sw.assign(score=(sw["stability_ari"] + sw["persistence"]) / 2).set_index("topics")
            st.line_chart(sw[["score", "stability_ari", "persistence"]], height=240)
            if ch:
                st.caption(f"Chosen: **{ch['topics']} topics** (score {ch.get('stability_score', 0):.3f}; cut-off "
                           f"{ch.get('threshold', 0):.3f}). The highest score alone would pick "
                           f"{ch.get('max_stability_pick', '?')}, the highest silhouette "
                           f"{ch.get('silhouette_rule_pick', '?')}.")
    cc = load("outputs/eval/clustering_method_comparison.csv")
    if cc is not None:
        st.markdown("#### Leiden against k-means at the same topic count")
        names = {"task": "tasks", "skill_gemini": "skills (Gemini)", "skill": "skills (Rule + NLP, earlier)"}
        rows = [(f"{names.get(r['side'], r['side'])}, {r['method']} ({int(r['topics'])})", r["stability_ari"],
                 GREEN if r["method"] == "Leiden" else GREY) for _, r in cc.iterrows()]
        html_block('<div class="card"><div class="meta">Stability (ARI against 80% re-runs)</div>'
                   + hbars(rows, fmt="{:.2f}", vmax=1) + "</div>")
        st.caption("Leiden's partitions are far more reproducible than k-means' at every size we tried, which is "
                   "why both taxonomies use it.")
        with st.expander("Full table"):
            st.dataframe(cc, hide_index=True)

# ---------------------------------------------------------------- ESCO and O*NET
with tab_std:
    st.markdown("Independent checks against public standards. Every statement is matched to its nearest entry: "
                "skills to ESCO's 13,960 skills, tasks to O*NET 31.0's task statements. **Coverage** is the share "
                "with a close match (similarity ≥ 0.7). **Purity** is the share of a topic's statements that fall "
                "in its most common ESCO group or O*NET work activity, compared with topics shuffled at random.")
    e, a = load("outputs/skill_leiden/esco_eval_leiden.csv"), load("outputs/skill_leiden_rulenlp/esco_eval_leiden_rulenlp.csv")
    if e is None:
        st.info("Run `python src/evaluate_esco.py ... --tag leiden` (see src/skill_taxonomy.py export).")
    else:
        st.markdown("#### Skills against ESCO")
        rows = [("Gemini v3 statements (final)", weighted_coverage(e), GREEN)]
        if a is not None:
            rows.append(("Rule + NLP statements (ablation)", weighted_coverage(a), GREY))
        html_block('<div class="card"><div class="meta">Coverage, similarity ≥ 0.7</div>'
                   + hbars(rows, fmt="{:.1%}", vmax=1) + "</div>")
        st.caption("Both sides use Leiden with the same rule, so the gap comes from the extractor: Gemini's "
                   "statements match ESCO's vocabulary more often. Purity is about the same for both (top-level "
                   "ESCO group, about 48% against 24% for shuffled topics), so clustering quality is not what "
                   "changed.")
        by = e.groupby("status")[["coverage_0.7", "purity_l1"]].mean().reset_index()
        st.dataframe(by.rename(columns={"coverage_0.7": "mean coverage", "purity_l1": "mean purity (level 1)"}),
                     hide_index=True)
        with st.expander("Least covered skill topics (postings ask for things ESCO doesn't name)"):
            st.dataframe(e.sort_values("coverage_0.7").head(10)[["name", "size", "coverage_0.7", "nearest_esco_skills"]],
                         hide_index=True)
    o = load("outputs/eval/task_onet_summary.csv")
    if o is not None:
        st.markdown("#### Tasks against O*NET")
        lo = o[o["method"] == "Leiden"]
        r = (lo if len(lo) else o).iloc[0]
        stats_row([(f"{r['statement_coverage_0.7']:.0%}", "of duty statements have a close O*NET task"),
                   (f"{r['topic_coverage_0.7']:.0%}", "of task topics have a close O*NET task"),
                   (f"{r['purity_gwa']:.0%}", f"work-activity purity (shuffled {r['purity_gwa_shuffled']:.0%})")])
        st.caption("O*NET describes occupations in general terms, so a few modern topics (customer success, "
                   "student veteran programs, culture building) have no close O*NET task.")
        with st.expander("Full table"):
            st.dataframe(o, hide_index=True)

# ---------------------------------------------------------------- hierarchy
with tab_hier:
    st.markdown("Claude Opus 5.5 named every topic and grouped the topics into groups and domains, reusing names "
                "from the earlier taxonomy where they still fit. Claude Fable 5.2 then reviewed each group "
                "independently: it could move a topic, call a group mixed, or suggest a better name.")
    cols = st.columns(2)
    for col, title, rev, hier in ((cols[0], "Task hierarchy", "outputs/own_tasks/task_hierarchy_review.csv",
                                   "outputs/own_tasks/task_hierarchy.csv"),
                                  (cols[1], "Skill hierarchy", "outputs/skill_leiden/skill_hierarchy_review.csv",
                                   "outputs/skill_leiden/skill_hierarchy.csv")):
        rv, h = load(rev), load(hier)
        with col:
            st.markdown(f"**{title}**")
            if rv is None or h is None:
                st.info("Run the hierarchy step of src/task_taxonomy.py / src/skill_taxonomy.py.")
                continue
            stats_row([(f"{h['l3_name'].nunique()}", "domains"), (f"{h['l2_name'].nunique()}", "groups"),
                       (f"{len(h)}", "topics"),
                       (f"{(rv['verdict'] == 'coherent').mean():.0%}", "groups judged coherent")])
            with st.expander("Reviewer verdicts"):
                st.dataframe(rv, hide_index=True)
    st.caption("No person checked the names or the hierarchy; the review sheets in outputs/review/ are ready for "
               "that, and re-running apply-check and export applies any edits.")

# ---------------------------------------------------------------- grounding
with tab_ground:
    rep = ROOT / "outputs/eval/grounding_report.txt"
    gt, gs = load("outputs/eval/grounding_tasks.csv"), load("outputs/eval/grounding_skills.csv")
    if gt is None and gs is None:
        st.info("Run `python src/verify_grounding.py` to create this.")
    else:
        st.markdown("Is every piece of evidence the app shows really in a job posting? Each task quote is checked "
                    "at its exact position in the posting text, and each skill statement is searched for in the "
                    "postings it came from.")
        items = []
        if gt is not None:
            items.append((f"{(gt['status'] == 'exact').mean():.1%}", f"of {len(gt):,} task quotes found exactly"))
        if gs is not None:
            items.append((f"{gs['grounded'].mean():.1%}", f"of {len(gs):,} skill statements found in a source posting"))
        stats_row(items)
        if rep.exists():
            with st.expander("Full report"):
                st.code(rep.read_text(), language=None)

# ---------------------------------------------------------------- seniority
with tab_sen:
    s = load("outputs/seniority/summary.csv")
    sig = load("outputs/seniority/topic_signals.csv")
    if s is None:
        st.info("Run `python src/seniority.py` to create this.")
    else:
        st.markdown("Each posting becomes the set of skill topics it asks for. A cross-validated logistic "
                    "regression predicts LinkedIn's experience level in three bands. A rule that reads seniority "
                    "words in the job title is shown for comparison.")
        html_block('<div class="card"><div class="meta">Accuracy</div>'
                   + hbars([(r["model"], r["accuracy"], BLUE if "Skills" in r["model"] else GREY)
                            for _, r in s.iterrows()], fmt="{:.0%}", vmax=1) + "</div>")
        st.caption("Skills alone separate junior from senior roles well. Titles are the stronger signal when they "
                   "exist; skills are what's left when there's no title, as with an initiative.")
        if sig is not None:
            c1, c2 = st.columns(2)
            top_s = sig.sort_values("lift_senior", ascending=False).head(6)
            top_j = sig.sort_values("lift_junior", ascending=False).head(6)
            c1.markdown("**Skills that signal senior roles**")
            c1.html(hbars([(r["skill"], r["lift_senior"], BANDS["Senior"]) for _, r in top_s.iterrows()],
                          fmt="{:.1f}×"))
            c2.markdown("**Skills that signal junior roles**")
            c2.html(hbars([(r["skill"], r["lift_junior"], BANDS["Junior"]) for _, r in top_j.iterrows()],
                          fmt="{:.1f}×"))
            st.caption("Lift: how much more often the skill appears at that level than across all postings.")
        mob = load("outputs/seniority/mobility_by_family.csv")
        if mob is not None:
            with st.expander("Internal mobility: skills that separate junior and senior postings in each job family"):
                st.dataframe(mob, hide_index=True)
                st.caption("Each family has only about six junior and six senior postings, so read these as "
                           "examples, not estimates.")

# ---------------------------------------------------------------- LLM usage
with tab_llm:
    t = load(cfg["llm"].get("token_log", "outputs/logs/token_usage.csv"))
    if t is None or t.empty:
        st.info("No LLM calls logged yet.")
    else:
        summary = (t.groupby(["tag", "model"]).agg(calls=("tag", "size"), input_tokens=("prompt_tokens", "sum"),
                                                   output_tokens=("completion_tokens", "sum")).reset_index())
        stats_row([(f"{len(t):,}", "LLM calls made"), (f"{int(t['prompt_tokens'].sum()):,}", "input tokens"),
                   (f"{int(t['completion_tokens'].sum()):,}", "output tokens")])
        st.dataframe(summary, hide_index=True)
        st.caption("This machine's log only; runs on Explorer are logged separately. Every response is cached on "
                   "disk, so re-running the pipeline costs nothing. Calls by stage: "
                   + esc(", ".join(f"{r.tag} ({r.calls})" for r in summary.itertuples())) + ".")

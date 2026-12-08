"""Results: every measured number behind the demo, read from outputs/."""
from pathlib import Path

import pandas as pd
import streamlit as st

import app_state
from ui import BANDS, BLUE, GREEN, esc, header, hbars, html_block, stats_row

ROOT = Path(__file__).resolve().parents[1]
cfg = app_state.config()


def load(rel):
    p = ROOT / rel
    return pd.read_csv(p) if p.exists() else None


header("Results",
       "What we measured and how. Every number on this page is read from the evaluation files in outputs/, "
       "so it always matches the latest run.")

tab_init, tab_ext, tab_esco, tab_hier, tab_sen, tab_llm = st.tabs(
    ["Initiative matching", "Extraction", "ESCO agreement", "Hierarchy", "Seniority", "LLM usage"])

with tab_ext:
    sem = load("outputs/eval/extractor_comparison_semantic.csv")
    lex = load("outputs/eval/extractor_comparison.csv")
    x = sem if sem is not None else lex
    if x is None:
        st.info("Run `python src/gemini_extraction.py --source golden`, then `python src/compare_extractors.py`.")
    else:
        mode = "semantic (Qwen cosine ≥ 0.6)" if sem is not None else "lexical (close word match)"
        st.markdown("Each extractor is scored against the 100-posting golden set. A predicted skill counts as "
                    f"correct when it matches a golden skill; matching here is **{mode}**.")
        html_block('<div class="card wte">' + '<div class="label">F1</div>'
                   + hbars([(r["method"], r["f1"], BLUE if "Gemini" in r["method"] else "#64748B")
                            for _, r in x.iterrows()], fmt="{:.2f}", vmax=1) + "</div>")
        st.dataframe(x, hide_index=True)
        st.caption("Lexical matching is stricter than semantic matching, so its numbers are lower for every method; "
                   "compare methods within one table, not across tables.")


with tab_init:
    g = load("outputs/eval/gold_eval_summary.csv")
    if g is None:
        st.info("Run `python src/evaluate_gold.py --compare` to create this.")
    else:
        alpha = cfg["scoring"]["alpha"]
        llm_on = bool(cfg["llm"]["enabled"])
        cur = g[(g["alpha"] == alpha) & (g["llm_decomposition"] == llm_on)]
        if "dedupe" in g:
            cur = cur[cur["dedupe"]]
        c = (cur if len(cur) else g).iloc[0]
        st.markdown("Each of the gold initiatives is scored from its raw text: the system must find the "
                    "expected task and skills on its own.")
        stats_row([(f"{c['task_hit@1']:.0%}", "right task ranked first"),
                   (f"{c['task_hit@3']:.0%}", "right task in the top three"),
                   (f"{c['skill_P@1']:.0%}", "top skill is an expected one"),
                   (f"{c['skill_R@5']:.0%}", "expected skills found in the top five")])
        st.markdown("#### How the settings compare")
        rows = []
        for _, r in g.iterrows():
            name = f"α = {r['alpha']:.2f}" + (", Claude decomposition" if r["llm_decomposition"] else "")
            if "dedupe" in g and not r["dedupe"]:
                name += ", duplicates shown"
            rows.append((name, r["skill_R@5"], GREEN if (r["alpha"] == alpha and r["llm_decomposition"] == llm_on) else BLUE))
        html_block('<div class="card"><div class="meta">Expected skills found in the top five</div>'
                   + hbars(rows, fmt="{:.0%}", vmax=1) + "</div>")
        st.caption("α weights direct initiative-to-skill similarity against similarity through the matched tasks. "
                   "Green is the setting the demo uses. Caveat: α was chosen on these same initiatives, so the "
                   "new held-out initiatives are the fairer test.")
        with st.expander("Full table"):
            st.dataframe(g, hide_index=True)

with tab_esco:
    e = load("outputs/eval/esco_subsets.csv")
    if e is None:
        st.info("Run `python src/hierarchy_eval.py` to create this.")
    else:
        st.markdown("Every statement is matched to its nearest of ESCO's 13,960 skills. **Coverage** is the share "
                    "with a close match (similarity ≥ 0.7). **Purity** is the share of a topic's statements that "
                    "fall in its most common ESCO group; topics shuffled at random score about 25%.")
        html_block('<div class="card"><div class="meta">Coverage</div>'
                   + hbars([(r["subset"], r["coverage_0.7"]) for _, r in e.iterrows()], fmt="{:.1%}", vmax=1)
                   + '<div class="meta" style="margin-top:10px">Purity, ESCO level 1</div>'
                   + hbars([(r["subset"], r["purity_l1"], GREEN) for _, r in e.iterrows()], fmt="{:.1%}", vmax=1)
                   + "</div>")
        st.caption("Topics rated 'keep' when they were named agree with ESCO most, which supports the naming "
                   "model's quality ratings.")

with tab_hier:
    h = load("outputs/eval/hierarchy_comparison_final.csv")
    j = load("outputs/eval/hierarchy_comparison_strict_fablejudge.csv")
    if h is None:
        st.info("Run `python src/apply_hierarchy_edits.py` to create this.")
    else:
        h = h.set_index(h.columns[0])
        cur, new = h.columns[0], h.columns[-1]

        def lift(col, level):
            return h.loc[f"{level}_esco_purity_l1", col] / h.loc[f"{level}_esco_purity_l1_chance", col]

        st.markdown("The first hierarchy came from Ward clustering of topic centres. We rebuilt the domains and "
                    "groups with Claude Opus 5.5, kept all 107 topics unchanged, had Claude Fable 5.2 review "
                    "both versions independently, and made three edits by hand.")
        rows = [("Domains: ESCO purity over chance (old)", lift(cur, "domain"), "#8A94A6"),
                ("Domains: ESCO purity over chance (new)", lift(new, "domain"), GREEN),
                ("Groups: ESCO purity over chance (old)", lift(cur, "group"), "#8A94A6"),
                ("Groups: ESCO purity over chance (new)", lift(new, "group"), GREEN)]
        if j is not None:
            j = j.set_index(j.columns[0])
            for level in ("domain", "group"):
                k = f"{level}_coherent_share"
                if k in j.index:
                    rows += [(f"{level.title()}s judged coherent by Fable (old)", j.loc[k, j.columns[0]], "#8A94A6"),
                             (f"{level.title()}s judged coherent by Fable (new)", j.loc[k, j.columns[-1]], GREEN)]
        html_block('<div class="card">' + hbars(rows[:4], fmt="{:.2f}×", vmax=2)
                   + ('<div style="margin-top:10px"></div>' + hbars(rows[4:], fmt="{:.0%}", vmax=1) if len(rows) > 4 else "")
                   + "</div>")
        st.caption("Silhouette is lower for the new hierarchy, as expected: Ward builds groups from the same "
                   "embeddings that silhouette measures. ESCO is the independent check.")
        with st.expander("Full comparison"):
            st.dataframe(h)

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
                   + hbars([(r["model"], r["accuracy"], BLUE if "Skills" in r["model"] else "#8A94A6")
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
        st.caption("Every response is cached on disk, so re-running the pipeline costs nothing. Calls by stage: "
                   + esc(", ".join(f"{r.tag} ({r.calls})" for r in summary.itertuples())) + ".")

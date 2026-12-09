"""Skill taxonomy: the hierarchy map, one topic in detail, and phrase search."""
import streamlit as st

import app_state
from ui import INDIGO, SAFFRON, TEAL, badge, card, esc, header, html_block, path_html, result_card, tint

ex = app_state.explorer()
cfg = app_state.config()
colors = app_state.domain_colors()
tax = ex.tax
doms = ex.domains()

header("Skill taxonomy",
       f"{len(tax)} skill topics learned from job postings, organised into {tax['parent_group'].nunique()} groups "
       f"and {tax['top_level_domain'].nunique()} domains. Requirement topics such as degrees, licences and "
       "schedules sit in their own branch and are left out of skill answers.")

html_block('<div class="wte"><div class="legend">' + "".join(
    f'<span><i style="background:{colors[d]}"></i>{esc(d)}</span>' for d in doms["top_level_domain"]) + "</div></div>")

tab_map, tab_topic, tab_search = st.tabs(["Hierarchy", "Topic detail", "Search a skill phrase"])

with tab_map:
    for _, d in doms.iterrows():
        dn, col = d["top_level_domain"], colors[d["top_level_domain"]]
        groups = []
        dmax = tax.loc[tax["top_level_domain"] == dn, "statement_count"].max()
        for g, gg in tax[tax["top_level_domain"] == dn].groupby("parent_group"):
            gg = gg.sort_values("statement_count", ascending=False)
            leaves = "".join(
                f'<div class="lf"><span>{esc(r.skill_name)}</span><span class="b" title="{r.statement_count} statements">'
                f'<div style="width:{r.statement_count / dmax * 100:.0f}%;background:{col}"></div></span></div>'
                for r in gg.itertuples())
            groups.append(f'<div class="group" style="background:{tint(col, "0F")};border:1px solid {tint(col, "33")}">'
                          f'<div class="gh"><span class="gn">{esc(g)}</span><span class="cnt" style="color:{col}">'
                          f'{len(gg)}</span></div>{leaves}</div>')
        tag = badge("requirements, not skills", SAFFRON) if d["requirement"] else ""
        html_block(f'<div class="wte domain" style="border-top:4px solid {col}"><div class="dh">'
                   f'<span class="dn"><i class="dot" style="background:{col}"></i>{esc(dn)}</span>'
                   f'<span class="meta">{d["topics"]} topics, {int(d["statements"]):,} statements</span></div>'
                   f'<div class="dd">{esc(d["description"])} {tag}</div><div class="groups">{"".join(groups)}</div></div>')
    st.caption(f"Hierarchy file: {ex.hierarchy_source}. Built by Claude Opus 5.5 over the {len(tax)} Leiden topics "
               "and reviewed group by group by Claude Fable 5.2. See Results for the reviewer's verdicts.")

with tab_topic:
    ordered = tax.sort_values(["top_level_domain", "parent_group", "skill_name"])
    names = dict(zip(tax["skill_id"], tax["skill_name"]))
    sid = st.selectbox("Topic", ordered["skill_id"].tolist(), format_func=lambda i: names[i])
    t = ex.topic(sid)
    col = colors.get(t["top_level_domain"], INDIGO)
    tags = badge(str(t["status"]).replace("_", " "), TEAL if t["status"] == "keep" else SAFFRON)
    if t["requirement"]:
        tags += badge("requirement topic", SAFFRON)
    if t["statement_count"] <= cfg["skills"].get("low_support_max", 5):
        tags += badge("thin topic", SAFFRON)
    esco = ""
    if t.get("coverage_0.7") == t.get("coverage_0.7") and t.get("coverage_0.7") is not None:
        esco = (f'<div class="meta">ESCO coverage <b>{t["coverage_0.7"]:.0%}</b>, purity <b>{t["purity_l1"]:.0%}</b>, '
                f'mostly in ESCO group <b>{esc(t["top_esco_group_l1"])}</b></div>'
                f'<div class="meta">Closest ESCO skills: <b>{esc(t["nearest_esco_skills"])}</b></div>')
    html_block(card(f'<h4>{esc(t["skill_name"])}</h4>' + path_html([t["top_level_domain"], t["parent_group"]], col)
                    + tags + f'<div class="desc">{esc(t["description"])}</div>'
                    + f'<div class="meta"><b>{t["statement_count"]}</b> statements</div>' + esco, col))
    if t.get("group_description"):
        st.caption(f"About this group: {t['group_description']}")
    html_block(card('<div class="label">Statements in this topic</div>'
                    + "".join(badge(x) for x in t["examples"][:60])
                    + (f'<div class="note">and {len(t["examples"]) - 60} more</div>' if len(t["examples"]) > 60 else "")))

with tab_search:
    st.caption("Type a skill phrase to find the closest topics. On a laptop only pre-embedded phrases work; "
               "on a GPU node any phrase does.")
    cached = ex.cached_phrases(cfg.get("demo_skill_phrases", []))
    if cached:
        bcols = st.columns(len(cached))
        for c, p in zip(bcols, cached):
            if c.button(p, key=f"phrase_{p}"):
                st.session_state["skill_phrase"] = p
    phrase = st.text_input("Skill phrase", key="skill_phrase", placeholder="e.g. budget forecasting")
    if phrase:
        hits = ex.search(phrase)
        if hits is None:
            st.info("This phrase isn't pre-embedded and there's no GPU here. "
                    + ("Try one of the buttons above." if cached else
                       "The example phrases get embedded at the next precompute run on Explorer."))
        else:
            for rank, (tid, sim) in enumerate(hits, 1):
                r = tax[tax["skill_id"] == tid].iloc[0]
                c = colors.get(r["top_level_domain"], INDIGO)
                html_block(result_card(rank, r["skill_name"], [r["top_level_domain"], r["parent_group"]], c, sim,
                                       f'<div class="desc">{esc(r["description"])}</div>'))

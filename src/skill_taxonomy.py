"""Full Leiden rebuild of the skill taxonomy: name, build the hierarchy, review, export (Harish, Dec 9 addendum).

Built on the Gemini v3 statements (--source gemini, the default); --source rulenlp runs the same steps on the
Rule + NLP statements for the ablation. The k-means Rule + NLP taxonomy (outputs/skill_taxonomy_k100_final.csv)
stays untouched as the fallback.

    python src/build_gemini_statements.py [--embed]  # Gemini v3 statement table, then embeddings (GPU)
    python src/leiden_sweep.py --side skill_gemini     # choose the topic count (CPU, about 45 minutes)
    python src/skill_taxonomy.py name                  # Claude names and rates every topic, and marks requirements
    python src/skill_taxonomy.py hierarchy             # Claude proposes domains/groups reusing the k-means names,
                                                       # a second model reviews it; writes the human check sheet
    python src/skill_taxonomy.py apply-check           # after the human check
    python src/skill_taxonomy.py export                # engine-ready files + the config lines to switch
Then: evaluate_esco.py on the new labels, seniority.py, internal_mobility.py, gemini_extraction.py --map-topics,
cooccurrence.py --direct, remap_gold.py --side skill, evaluate_gold.py (see the pipeline steps in README.md).

Writes outputs/skill_leiden/ (topics, hierarchy, taxonomy, review), outputs/review/skill_topic_names_check.csv,
outputs/review/skill_hierarchy_check.csv and data/processed/skill_leiden_labels.npy.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hierarchy_review import review  # noqa: E402
from task_taxonomy import STATUS, cluster_text, make_llm, top_keywords, unit  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {  # statements, embeddings, sweep choice, output folder
    "gemini": ("data/processed/gemini_unique_statements.csv", "data/processed/gemini_embeddings.npy",
               "outputs/eval/leiden_choice_skill_gemini.json", "outputs/skill_leiden"),
    "rulenlp": ("data/processed/unique_statements_cleaned.csv", "data/processed/embeddings.npy",
                "outputs/eval/leiden_choice_skill.json", "outputs/skill_leiden_rulenlp"),
}
STATEMENTS, EMB, CHOICE, OUT = (ROOT / p for p in SOURCES["gemini"])
TOPICS = OUT / "skill_topics.csv"
HIER = OUT / "skill_hierarchy.csv"
TAX = OUT / "skill_taxonomy.csv"
ESCO_TOPICS = OUT / "topics.csv"
FINAL_LABELS = ROOT / "data/processed/skill_leiden_labels.npy"


def configure(source: str):
    """Point every path at one statement source (gemini = final, rulenlp = ablation)."""
    global STATEMENTS, EMB, CHOICE, OUT, TOPICS, HIER, TAX, ESCO_TOPICS, FINAL_LABELS
    STATEMENTS, EMB, CHOICE, OUT = (ROOT / p for p in SOURCES[source])
    TOPICS, HIER, TAX, ESCO_TOPICS = OUT / "skill_topics.csv", OUT / "skill_hierarchy.csv", OUT / "skill_taxonomy.csv", OUT / "topics.csv"
    FINAL_LABELS = ROOT / ("data/processed/skill_leiden_labels.npy" if source == "gemini"
                           else "data/processed/skill_leiden_rulenlp_labels.npy")
NAMES_CHECK = ROOT / "outputs/review/skill_topic_names_check.csv"
HIER_CHECK = ROOT / "outputs/review/skill_hierarchy_check.csv"
PRIOR = ROOT / "outputs/topics/hierarchy_k100_v2_final.csv"
MODEL, REVIEWER = "claude-opus-5-5", "claude-fable-5-2"
REQ_DOMAIN = "Job Requirements & Work Conditions"


def choice(n=None):
    side = "skill_gemini" if "gemini" in CHOICE.name else "skill"
    if n:
        return n, ROOT / f"data/processed/{side}_leiden_labels_n{n}.npy"
    if not CHOICE.exists():
        sys.exit(f"Run `python src/leiden_sweep.py --side {side}` first (or pass --n).")
    c = json.loads(CHOICE.read_text())
    return int(c["topics"]), ROOT / c["labels"]


def load(n=None):
    k, path = choice(n)
    texts = pd.read_csv(STATEMENTS)["statement"].astype(str).to_numpy()
    if not EMB.exists():
        sys.exit(f"{EMB} missing: run `python src/build_gemini_statements.py --embed` on a GPU node.")
    X = unit(np.load(EMB))
    lab = np.load(path)
    assert len(texts) == len(X) == len(lab), "statements, embeddings and labels don't line up"
    return k, texts, X, lab


def name(n=None, model=MODEL, workers=8):
    k, texts, X, lab = load(n)
    keywords = top_keywords(texts, lab)
    rng = np.random.default_rng(42)
    template = (ROOT / "prompts/skill_topic_naming.txt").read_text(encoding="utf-8")
    prompts = {c: template.format(cluster=cluster_text(c, texts, lab, X, keywords, rng)) for c in np.unique(lab)}
    llm = make_llm(model)

    def one(c):
        out = llm.complete_json(prompts[c], tag="skill_topic_naming")
        return c, out if isinstance(out, dict) else {}

    rows = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in as_completed([pool.submit(one, c) for c in prompts]):
            try:
                c, o = fut.result()
            except Exception as e:  # finished answers are cached; re-run to retry
                print(f"FAILED: {str(e)[:150]}")
                continue
            q = str(o.get("quality", "")).lower()
            q = q if q in STATUS else "mixed"
            kind = "requirement" if str(o.get("kind", "")).lower().startswith("req") else "skill"
            idx = np.where(lab == c)[0]
            order = idx[np.argsort(-(X[idx] @ unit(X[idx].mean(0))))[:3]]
            rows.append({"topic_id": int(c), "name": str(o.get("name", "")).strip(),
                         "description": str(o.get("description", "")).strip(), "quality_rating": q,
                         "status": STATUS[q], "kind": kind, "reason": str(o.get("reason", "")).strip(),
                         "size": int(len(idx)), "keywords": ", ".join(keywords[c]),
                         "examples": " | ".join(texts[order])})
            print(f"[{len(rows)}/{len(prompts)}] {c} {rows[-1]['name']} ({q}, {kind})")
    if not rows:
        sys.exit("Every naming call failed (see the FAILED lines above); nothing was written. Fix the cause "
                 "(often: ANTHROPIC_API_KEY not set in this shell) and run `name` again.")
    topics = pd.DataFrame(rows).sort_values("topic_id")
    OUT.mkdir(parents=True, exist_ok=True)
    topics.to_csv(TOPICS, index=False)
    sheet = topics[["topic_id", "name", "quality_rating", "kind", "size", "examples", "reason"]].copy()
    sheet["human_ok"], sheet["better_name"], sheet["human_note"] = "", "", ""
    NAMES_CHECK.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(NAMES_CHECK, index=False)
    print(f"\nSaved {len(topics)} topics -> {TOPICS}\n" + topics["quality_rating"].value_counts().to_string()
          + f"\nrequirement topics: {(topics['kind'] == 'requirement').sum()}"
          + f"\nHuman check of names and ratings: {NAMES_CHECK}")
    if len(topics) < len(prompts):
        print(f"{len(prompts) - len(topics)} topics failed: run `name` again")


def prior_names(prior: Path) -> str:
    if not prior or not Path(prior).exists():
        return "There is no earlier version of this hierarchy; choose new group and domain names."
    old = pd.read_csv(prior)
    lines = [f"- {d}: {', '.join(sorted(g['parent_group'].dropna().unique()))}" for d, g in old.groupby("top_level_domain")]
    return ("The earlier (k-means) version of this taxonomy used the domains and groups below. Reuse a name when "
            "the group you form covers the same skills; create a new name only where these leaves genuinely do "
            "not fit the earlier structure.\n" + "\n".join(lines))


def hierarchy(n=None, model=MODEL, reviewer=REVIEWER, prior=PRIOR):
    k, texts, X, lab = load(n)
    topics = pd.read_csv(TOPICS)
    if set(topics["topic_id"]) != set(np.unique(lab).tolist()):
        sys.exit(f"{TOPICS} does not match the current partition: run `name` first.")
    leaves = topics[topics["status"] != "noise"].copy()
    cent = {int(c): unit(X[lab == c].mean(0)) for c in leaves["topic_id"]}
    req = sorted(leaves.loc[leaves["kind"] == "requirement", "topic_id"].astype(int))
    table = "\n".join(f"{r.topic_id} | {r.name} | {str(r.description)[:160]} | {r.quality_rating} | {r.kind} | {r.size}"
                      for r in leaves.itertuples())
    g = max(8, round(len(leaves) / 4.5))
    prompt = (ROOT / "prompts/skill_hierarchy.txt").read_text(encoding="utf-8").format(
        n_leaves=len(leaves), leaves=table, n_domains="6 to 8", n_groups=f"{max(6, g - 4)} to {g + 4}",
        requirement_ids=", ".join(map(str, req)) or "none", requirement_domain=REQ_DOMAIN,
        prior_names=prior_names(prior))
    out = make_llm(model).complete_json(prompt, tag="skill_hierarchy")

    known = set(leaves["topic_id"].astype(int))
    rows, placed = [], set()
    for d_i, d in enumerate(out.get("domains", []) if isinstance(out, dict) else [], 1):
        for g_i, grp in enumerate(d.get("groups", []), 1):
            for leaf in grp.get("leaf_ids", []):
                try:
                    leaf = int(leaf)
                except (TypeError, ValueError):
                    continue
                if leaf in known and leaf not in placed:
                    placed.add(leaf)
                    rows.append({"topic_id": leaf, "l2_id": f"G{d_i}.{g_i}", "l2_name": grp.get("name", ""),
                                 "l2_description": grp.get("description", ""), "l3_id": f"D{d_i}",
                                 "l3_name": d.get("name", ""), "l3_description": d.get("description", ""),
                                 "placed_by": "llm"})
    h = pd.DataFrame(rows)
    if h.empty:
        sys.exit("The model returned no usable hierarchy; re-run with another --model.")

    def gcent(df):
        return {gid: unit(np.mean([cent[t] for t in grp["topic_id"]], 0)) for gid, grp in df.groupby("l2_id")}

    def nearest(leaf, df, want_req):
        cands = {gid: v for gid, v in gcent(df).items()
                 if (df.loc[df["l2_id"] == gid, "l3_name"].iloc[0] == REQ_DOMAIN) == want_req}
        return max(cands, key=lambda gid: float(cent[leaf] @ cands[gid])) if cands else None

    notes = []
    for leaf in sorted(known - placed):  # repair: a leaf the model left out joins its nearest fitting group
        gid = nearest(leaf, h, leaf in req) or nearest(leaf, h, not (leaf in req))
        h = pd.concat([h, pd.DataFrame([{**h[h["l2_id"] == gid].iloc[0].to_dict(), "topic_id": leaf,
                                          "placed_by": "nearest group (model left it out)"}])])
        notes.append(f"{leaf} was left out; placed by similarity")
    for leaf in known:  # repair: requirements only in the requirement domain, and nothing else there
        row = h[h["topic_id"] == leaf].iloc[0]
        if (row["l3_name"] == REQ_DOMAIN) != (leaf in req):
            gid = nearest(leaf, h[h["topic_id"] != leaf], leaf in req)
            if gid:
                ref = h[h["l2_id"] == gid].iloc[0]
                for c in ["l2_id", "l2_name", "l2_description", "l3_id", "l3_name", "l3_description"]:
                    h.loc[h["topic_id"] == leaf, c] = ref[c]
                h.loc[h["topic_id"] == leaf, "placed_by"] = "moved: requirement rule"
                notes.append(f"{leaf} moved to {ref['l2_name']} (requirement rule)")

    h = h.merge(leaves[["topic_id", "name", "description", "quality_rating", "kind", "size"]], on="topic_id")
    verdicts = renames = pd.DataFrame()
    if reviewer:
        h, verdicts, renames = review(make_llm(reviewer), h, "skills", "skill", leaf_col="topic_id")
        print(f"Review by {reviewer}: {len(h.attrs['moves'])} leaves moved, "
              f"{(verdicts['verdict'] == 'mixed').sum() if len(verdicts) else 0} of {h['l2_name'].nunique()} groups "
              f"called mixed, {len(renames)} renames suggested")
        verdicts.to_csv(OUT / "skill_hierarchy_review.csv", index=False)
        renames.to_csv(OUT / "skill_hierarchy_renames.csv", index=False)

    h = h.sort_values(["l3_id", "l2_id", "topic_id"]).reset_index(drop=True)
    h["group_size"] = h.groupby("l2_id")["topic_id"].transform("size")
    gc = gcent(h)
    sims = [(float(cent[r.topic_id] @ gc[r.l2_id]),
             max(((float(cent[r.topic_id] @ v), gid) for gid, v in gc.items() if gid != r.l2_id), default=(0, "")))
            for r in h.itertuples()]
    h["sim_own_group"] = [round(s, 3) for s, _ in sims]
    h["nearest_other_group"] = [h.loc[h["l2_id"] == o[1], "l2_name"].iloc[0] if o[1] else "" for _, o in sims]
    h["sim_nearest_other"] = [round(o[0], 3) for _, o in sims]
    h.to_csv(HIER, index=False)

    check = h[["l3_name", "l2_name", "topic_id", "name", "kind", "sim_own_group", "nearest_other_group",
               "sim_nearest_other", "placed_by"]].copy()
    check["closer_to_other_group"] = h["sim_nearest_other"] > h["sim_own_group"]
    if len(verdicts):
        v = verdicts.drop_duplicates("group").set_index("group")
        check["review_group_verdict"] = check["l2_name"].map(v["verdict"]).fillna("")
        check["review_group_note"] = check["l2_name"].map(v["note"]).fillna("")
    if len(renames):
        r = renames[renames["level"] == "group"].drop_duplicates("old").set_index("old")
        check["suggested_group_name"] = check["l2_name"].map(r["new"]).fillna("")
    check["flag"], check["move_to_group"] = "", ""
    HIER_CHECK.parent.mkdir(parents=True, exist_ok=True)
    check.to_csv(HIER_CHECK, index=False)
    for x in notes:
        print("  repair:", x)
    print(f"{h['l3_id'].nunique()} domains, {h['l2_id'].nunique()} groups, {len(h)} leaves "
          f"({(h['l3_name'] == REQ_DOMAIN).sum()} in {REQ_DOMAIN}; "
          f"{int(check['closer_to_other_group'].sum())} closer to another group's centroid)")
    print(f"Saved {HIER}\nHuman check: {HIER_CHECK}")


def apply_check():
    h, chk = pd.read_csv(HIER), pd.read_csv(HIER_CHECK, dtype=str).fillna("")
    groups = h.drop_duplicates("l2_name").set_index("l2_name", drop=False)
    moved = 0
    for r in chk[chk["move_to_group"].str.strip() != ""].itertuples():
        target = r.move_to_group.strip()
        if target not in groups.index:
            print(f"  {r.topic_id}: unknown group '{target}', skipped")
            continue
        mask = h["topic_id"].astype(str) == str(r.topic_id)
        for c in ["l2_id", "l2_name", "l2_description", "l3_id", "l3_name", "l3_description"]:
            h.loc[mask, c] = groups.loc[target, c]
        h.loc[mask, "placed_by"] = "human check"
        moved += 1
    names = pd.read_csv(NAMES_CHECK, dtype=str).fillna("") if NAMES_CHECK.exists() else pd.DataFrame()
    renamed = 0
    for r in (names[names["better_name"].str.strip() != ""].itertuples() if len(names) else []):
        h.loc[h["topic_id"].astype(str) == str(r.topic_id), "name"] = r.better_name.strip()
        renamed += 1
    if renamed:  # keep the topics table (read by the O*NET/ESCO reports and the export) in step with the renames
        tp = pd.read_csv(TOPICS, dtype={"topic_id": str})
        new = {str(r.topic_id): r.better_name.strip() for r in names[names["better_name"].str.strip() != ""].itertuples()}
        tp["name"] = [new.get(str(i), n) for i, n in zip(tp["topic_id"], tp["name"])]
        tp.to_csv(TOPICS, index=False)
    group_renames = 0
    if "new_group_name" in chk.columns:
        todo = chk[chk["new_group_name"].astype(str).str.strip() != ""].drop_duplicates("l2_name")
        for old, new in zip(todo["l2_name"], todo["new_group_name"]):
            h.loc[h["l2_name"] == old, "l2_name"] = str(new).strip()
            group_renames += 1
    h["group_size"] = h.groupby("l2_id")["topic_id"].transform("size")
    h.to_csv(HIER, index=False)
    print(f"Applied {moved} moves, {renamed} topic renames and {group_renames} group renames -> {HIER}")


def export(n=None):
    k, texts, X, lab = load(n)
    h = pd.read_csv(HIER)
    topics = pd.read_csv(TOPICS).set_index("topic_id")
    keep = set(h["topic_id"].astype(int))
    final = np.where(np.isin(lab, list(keep)), lab, -1)
    np.save(FINAL_LABELS, final)
    tax = pd.DataFrame({"skill_id": h["topic_id"].astype(int), "skill_name": h["name"],
                        "short_description": h["description"], "parent_group": h["l2_name"],
                        "top_level_domain": h["l3_name"],
                        "statement_count": [int((final == t).sum()) for t in h["topic_id"]],
                        "status": h["topic_id"].map(topics["status"]), "kind": h["kind"],
                        "quality_rating": h["quality_rating"]}).sort_values("skill_id")
    tax.to_csv(TAX, index=False)
    tax.rename(columns={"skill_id": "topic", "skill_name": "name"})[["topic", "name", "status"]].to_csv(ESCO_TOPICS, index=False)
    req = sorted(tax.loc[tax["kind"] == "requirement", "skill_id"].astype(int).tolist())
    print(f"Exported {len(tax)} skill topics ({len(req)} requirement topics, "
          f"{int((final < 0).sum())} statements in noise topics left out) -> {TAX}")
    print("ESCO evaluation of the new topics:\n"
          f"  python src/evaluate_esco.py --labels {FINAL_LABELS.relative_to(ROOT)} --topics {ESCO_TOPICS.relative_to(ROOT)} "
          f"--emb {EMB.relative_to(ROOT)} --statements {STATEMENTS.relative_to(ROOT)} --tag leiden")
    print("To switch the engine, set in config.yaml under skills:\n"
          f"  statements_csv: {STATEMENTS.relative_to(ROOT)}\n"
          f"  embeddings_npy: {EMB.relative_to(ROOT)}\n"
          "  postings_csv: data/processed/gemini_statement_postings.csv\n"
          f"  labels_npy: {FINAL_LABELS.relative_to(ROOT)}\n"
          f"  taxonomy_csv: {TAX.relative_to(ROOT)}\n"
          "  hierarchy_override_csv: null\n"
          f"  esco_eval_csv: {(OUT / 'esco_eval_leiden.csv').relative_to(ROOT)}\n"
          f"  exclude_skill_ids: {req}\n"
          "  exclude_requirement_branch: false")


def ablation_topics(n=None):
    """Rule + NLP with Leiden, for the ablation: labels and a placeholder topics file so evaluate_esco.py can score
    coverage and purity without naming (names do not affect those numbers)."""
    k, texts, X, lab = load(n)
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(FINAL_LABELS, lab)
    pd.DataFrame({"topic": sorted(set(lab.tolist())), "name": [f"topic {t}" for t in sorted(set(lab.tolist()))],
                  "status": "keep"}).to_csv(ESCO_TOPICS, index=False)
    print(f"{k} topics -> {FINAL_LABELS} and {ESCO_TOPICS}\n"
          f"  python src/evaluate_esco.py --labels {FINAL_LABELS.relative_to(ROOT)} --topics {ESCO_TOPICS.relative_to(ROOT)} "
          f"--emb {EMB.relative_to(ROOT)} --statements {STATEMENTS.relative_to(ROOT)} --tag leiden_rulenlp")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["name", "hierarchy", "apply-check", "export", "ablation-topics"])
    ap.add_argument("--source", choices=list(SOURCES), default="gemini")
    ap.add_argument("--n", type=int, help="use this Leiden topic count instead of the sweep's choice")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--reviewer", default=REVIEWER)
    ap.add_argument("--prior", type=Path, default=PRIOR)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    configure(a.source)
    {"ablation-topics": lambda: ablation_topics(a.n), "name": lambda: name(a.n, a.model, a.workers), "hierarchy": lambda: hierarchy(a.n, a.model, a.reviewer, a.prior),
     "apply-check": apply_check, "export": lambda: export(a.n)}[a.step]()


if __name__ == "__main__":
    main()

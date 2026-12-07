"""Metrics for comparing skill hierarchies, and ESCO results by topic subset.

Uses the per-statement ESCO matches written by src/evaluate_esco.py (outputs/topics/esco_matches_k100.csv)
and the same definitions: coverage = share of kept statements whose nearest ESCO skill scores >= 0.7;
purity = mean over nodes of the share of covered statements that carry the node's most common ESCO group.

    python src/hierarchy_eval.py            # ESCO results by subset + metrics for the current hierarchy
Writes outputs/eval/esco_subsets.csv and outputs/eval/hierarchy_metrics_current.csv
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).resolve().parents[1]
THRESHOLD = 0.7
N_SHUFFLES = 20


def load_base(cfg: dict):
    s = cfg["skills"]
    emb = np.load(ROOT / s["embeddings_npy"])
    lab = np.load(ROOT / s["labels_npy"])
    tax = pd.read_csv(ROOT / s["taxonomy_csv"])
    m = pd.read_csv(ROOT / "outputs/topics/esco_matches_k100.csv")
    m["l1"] = m["esco_level1"].fillna("").str.split("; ").apply(lambda x: [g for g in x if g])
    m["l2"] = m["esco_level2"].fillna("").str.split("; ").apply(lambda x: [g for g in x if g])
    cent = {}
    for t in tax["skill_id"]:
        v = emb[lab == t].mean(0)
        cent[t] = v / np.linalg.norm(v)
    return tax, m, cent


def _purity(node_of_statement: pd.Series, options: pd.Series) -> float:
    scores = []
    for _, idx in node_of_statement.groupby(node_of_statement).groups.items():
        opts = options.loc[idx]
        c = Counter(g for o in opts for g in o)
        if not c:
            continue
        top = c.most_common(1)[0][0]
        scores.append(np.mean([top in o for o in opts]))
    return float(np.mean(scores)) if scores else np.nan


def esco_subsets(cfg: dict, tax: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    """Leaf-level coverage and purity for all topics / skill topics only / 'keep'-quality only."""
    req = set(cfg["skills"].get("exclude_skill_ids", []))
    keep_ids = set(tax.loc[tax["status"] == "keep", "skill_id"])
    subsets = {"All topics": set(tax["skill_id"]), "Skill topics only (requirements removed)": set(tax["skill_id"]) - req,
               "'keep'-quality topics only": keep_ids}
    rows = []
    for name, ids in subsets.items():
        d = m[m["topic"].isin(ids)]
        cov = d[d["similarity"] >= THRESHOLD]
        rows.append({"subset": name, "topics": len(ids), "statements": len(d),
                     "coverage_0.7": round((d["similarity"] >= THRESHOLD).mean(), 3),
                     "purity_l1": round(_purity(cov["topic"], cov["l1"]), 3),
                     "purity_l2": round(_purity(cov["topic"], cov["l2"]), 3)})
    return pd.DataFrame(rows)


def hierarchy_metrics(assign: pd.DataFrame, m: pd.DataFrame, cent: dict, seed: int = 0) -> dict:
    """assign: one row per leaf with columns skill_id, parent_group, top_level_domain."""
    a = assign.set_index("skill_id")
    ids = [i for i in a.index if i in cent]
    C = np.stack([cent[i] for i in ids])
    out = {"groups": a["parent_group"].nunique(), "domains": a["top_level_domain"].nunique()}
    sizes = a["parent_group"].value_counts()
    out["single_child_groups"] = int((sizes == 1).sum())
    out["largest_domain_share"] = round(a["top_level_domain"].value_counts(normalize=True).max(), 3)
    rng = np.random.default_rng(seed)
    cov = m[(m["similarity"] >= THRESHOLD) & m["topic"].isin(ids)].copy()
    for level, col in (("group", "parent_group"), ("domain", "top_level_domain")):
        labels = a.loc[ids, col].to_numpy(dtype=object)
        out[f"{level}_silhouette"] = round(float(silhouette_score(C, labels, metric="cosine")), 3)
        node = cov["topic"].map(a[col])
        out[f"{level}_esco_purity_l1"] = round(_purity(node, cov["l1"]), 3)
        shuffled = []
        for _ in range(N_SHUFFLES):  # same node sizes, leaves dealt out at random
            perm = dict(zip(ids, rng.permutation(labels)))
            shuffled.append(_purity(cov["topic"].map(perm), cov["l1"]))
        out[f"{level}_esco_purity_l1_chance"] = round(float(np.mean(shuffled)), 3)
    return out


def current_assignment(cfg: dict) -> pd.DataFrame:
    tax = pd.read_csv(ROOT / cfg["skills"]["taxonomy_csv"])
    return tax[["skill_id", "skill_name", "parent_group", "top_level_domain"]]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from initiative_engine import load_config

    cfg = load_config()
    tax, m, cent = load_base(cfg)
    out = ROOT / "outputs/eval"
    out.mkdir(parents=True, exist_ok=True)
    subs = esco_subsets(cfg, tax, m)
    subs.to_csv(out / "esco_subsets.csv", index=False)
    print("ESCO results by subset (leaf topics):\n" + subs.to_string(index=False))
    cur = hierarchy_metrics(current_assignment(cfg), m, cent)
    pd.DataFrame([cur]).to_csv(out / "hierarchy_metrics_current.csv", index=False)
    print("\nCurrent hierarchy:\n" + pd.Series(cur).to_string())

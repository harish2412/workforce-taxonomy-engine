"""Apply the team's hand-review edits to the LLM-built hierarchy, then re-score it.

Edits are listed below so the review is reproducible and can be quoted on a slide.

    python src/apply_hierarchy_edits.py
Reads  outputs/topics/hierarchy_k100_v2_strict.csv
Writes outputs/topics/hierarchy_k100_v2_final.csv and outputs/eval/hierarchy_comparison_final.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hierarchy_eval import current_assignment, hierarchy_metrics, load_base  # noqa: E402
from initiative_engine import load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "outputs/topics/hierarchy_k100_v2_strict.csv"
OUT = ROOT / "outputs/topics/hierarchy_k100_v2_final.csv"

# 1. move a leaf: skill_id -> existing group name
MOVES = {
    30: "Strategy & Operations",  # "Industry Domain Knowledge" is generic business knowledge, not engineering
}
# 2. split a group: old group -> {new group name: (description, [skill_ids])}; leaves keep their domain
SPLITS = {
    "Life Sciences & Healthcare": {
        "Healthcare & Pharma": ("Clinical patient care and pharmaceutical or biotech industry knowledge.", [14, 64]),
        "Chemistry & Laboratory Science": ("Chemistry, materials, environmental science and lab operations.",
                                           [19, 49, 77, 103]),
    },
}
# 3. rename a group
RENAMES = {
    "Sales, Marketing & Customer": "Sales, Marketing & Customer Service",
}


def main():
    h = pd.read_csv(SRC)
    log = []
    for sid, group in MOVES.items():
        target = h[h["parent_group"] == group]
        if target.empty:
            sys.exit(f"Move target group not found: {group}")
        row = target.iloc[0]
        old = h.loc[h["skill_id"] == sid, "parent_group"].iloc[0]
        for col in ("parent_group", "group_description", "top_level_domain", "domain_description", "branch"):
            h.loc[h["skill_id"] == sid, col] = row[col]
        log.append(f"moved {sid} ({h.loc[h['skill_id'] == sid, 'skill_name'].iloc[0]}): {old} -> {group}")
    for old, parts in SPLITS.items():
        for new, (desc, ids) in parts.items():
            mask = (h["parent_group"] == old) & h["skill_id"].isin(ids)
            if mask.sum() != len(ids):
                sys.exit(f"Split '{old}': not all of {ids} are in that group")
            h.loc[mask, "parent_group"] = new
            h.loc[mask, "group_description"] = desc
        if (h["parent_group"] == old).any():
            sys.exit(f"Split '{old}': some leaves were not assigned to a new group")
        log.append(f"split {old} -> {', '.join(parts)}")
    for old, new in RENAMES.items():
        if not (h["parent_group"] == old).any():
            sys.exit(f"Rename: group not found: {old}")
        h.loc[h["parent_group"] == old, "parent_group"] = new
        log.append(f"renamed {old} -> {new}")

    h.sort_values(["top_level_domain", "parent_group", "skill_name"]).to_csv(OUT, index=False)
    print("\n".join(log))
    print(f"Saved {OUT}  ({h['parent_group'].nunique()} groups, {h['top_level_domain'].nunique()} domains)")

    cfg = load_config()
    _, matches, cent = load_base(cfg)
    comp = pd.DataFrame({
        "current (Ward)": hierarchy_metrics(current_assignment(cfg), matches, cent),
        "v2 strict (LLM)": hierarchy_metrics(pd.read_csv(SRC), matches, cent),
        "v2 final (LLM + hand review)": hierarchy_metrics(h, matches, cent),
    })
    out = ROOT / "outputs/eval/hierarchy_comparison_final.csv"
    comp.to_csv(out)
    print("\n" + comp.to_string())
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()

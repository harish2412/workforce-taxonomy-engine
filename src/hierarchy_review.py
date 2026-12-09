"""Second-model review of a proposed hierarchy, shared by the task and skill taxonomy builds.

The builder model proposes domains and groups; a different model reviews every group (coherent / mixed),
proposes moves of clearly misplaced leaves into existing groups, and flags misleading names. Moves are applied;
renames are only suggested (they go to the human check sheet), so names stay reviewable.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "prompts/hierarchy_review.txt"


def review(llm, h: pd.DataFrame, kind: str, kind_singular: str, leaf_col: str = "leaf",
           name_col: str = "name") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """h: one row per leaf with leaf id, name, l2_id, l2_name, l2_description, l3_name.
    Returns (h with moves applied and a placed_by note, group verdicts, suggested renames)."""
    rows = "\n".join(f"{r[leaf_col]} | {r[name_col]} | {r['l2_name']} | {r['l3_name']}" for _, r in h.iterrows())
    groups = "\n".join(f"- {g.l2_name} (domain: {g.l3_name}): {g.l2_description}"
                       for g in h.drop_duplicates("l2_name").itertuples())
    out = llm.complete_json(PROMPT.read_text(encoding="utf-8").format(
        kind=kind, kind_singular=kind_singular, rows=rows, groups=groups), tag="hierarchy_review")
    out = out if isinstance(out, dict) else {}
    by_group = h.drop_duplicates("l2_name").set_index("l2_name", drop=False)
    h = h.copy()
    applied = []
    for m in out.get("moves", []) or []:
        try:
            leaf, target = type(h[leaf_col].iloc[0])(m.get("leaf_id")), str(m.get("to_group", "")).strip()
        except (TypeError, ValueError):
            continue
        mask = h[leaf_col] == leaf
        if not mask.any() or target not in by_group.index or (h.loc[mask, "l2_name"] == target).all():
            continue
        g = by_group.loc[target]
        old = h.loc[mask, "l2_name"].iloc[0]
        for c in ["l2_id", "l2_name", "l2_description", "l3_id", "l3_name", "l3_description"]:
            if c in h.columns:
                h.loc[mask, c] = g[c]
        h.loc[mask, "placed_by"] = f"moved by review from {old}: {str(m.get('reason', ''))[:120]}"
        applied.append({"leaf": leaf, "from": old, "to": target, "reason": m.get("reason", "")})
    verdicts = pd.DataFrame(out.get("group_verdicts", []) or [], columns=["group", "verdict", "note"])
    renames = pd.DataFrame(out.get("renames", []) or [], columns=["level", "old", "new", "reason"])
    h.attrs["moves"] = applied
    h.attrs["reviewer"] = getattr(llm, "model", "")
    return h, verdicts, renames

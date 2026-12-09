"""Carry the gold set's expected tasks or skills over to a rebuilt taxonomy, by member overlap.

Task side: the old and new taxonomies cluster the same task statements, so each old topic maps to the new topics
its members landed in (largest share first). Skill side: the new taxonomy is built on different statements (Gemini
v3 instead of Rule + NLP), so each old topic maps to the new topics with the closest centroids (same Qwen space).
The sheet shows the top 3 for every expected name; a person confirms or edits before the new gold file is written.

    python src/remap_gold.py --side task --old outputs/archive/own_tasks_k60
    python src/remap_gold.py --side skill            # old = k-means Rule + NLP, new = Leiden Gemini (skill_taxonomy.py)
    # check outputs/review/gold_remap_<side>.csv: edit confirmed where wrong, set reviewed = yes
    python src/remap_gold.py --side task --apply     # (and --side skill --apply)
--apply reads the gold file in config.yaml (gold_set.csv), replaces that side's column, and writes
outputs/gold_set_leiden.csv; point gold_set.csv at it once both sides are applied.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NEW_GOLD = ROOT / "outputs/gold_set_leiden.csv"
COLUMN = {"task": "expected_tasks", "skill": "expected_skills"}


def sheet_path(side):
    return ROOT / f"outputs/review/gold_remap_{side}.csv"


def key(s) -> str:
    return " ".join(str(s).lower().split())


def task_partitions(old_dir: Path):
    old_stm = pd.read_csv(old_dir / "engine_task_statements.csv", dtype={"task_id": str})
    old_tax = pd.read_csv(old_dir / "engine_task_taxonomy.csv", dtype={"task_id": str})
    new_stm = pd.read_csv(ROOT / "data/own_tasks/task_statements.csv", dtype={"task_id": str})
    new_tax = pd.read_csv(ROOT / "data/own_tasks/task_taxonomy.csv", dtype={"task_id": str})
    assert (old_stm["statement_id"].to_numpy() == new_stm["statement_id"].to_numpy()).all(), \
        "old and new task statements are not in the same order"
    return (old_stm["task_id"].to_numpy(), dict(zip(old_tax["task_id"], old_tax["name"])),
            new_stm["task_id"].to_numpy(), dict(zip(new_tax["task_id"], new_tax["name"])))


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def skill_centroids():
    """Old (k-means, Rule + NLP statements) and new (Leiden, Gemini statements) topic centroids in the same Qwen
    space. The statement sets differ, so the skill side maps by centroid similarity instead of member overlap."""
    def cents(emb, lab, tax, id_col, name_col):
        X = unit(np.load(ROOT / emb))
        lab = np.load(ROOT / lab)
        t = pd.read_csv(ROOT / tax)
        ids = [i for i in t[id_col] if (lab == i).any()]
        return ({i: n for i, n in zip(t[id_col], t[name_col])}, ids,
                np.stack([unit(X[lab == i].mean(0)) for i in ids]))
    old = cents("data/processed/embeddings.npy", "data/processed/topic_labels_k100_refined.npy",
                "outputs/skill_taxonomy_k100_final.csv", "skill_id", "skill_name")
    new = cents("data/processed/gemini_embeddings.npy", "data/processed/skill_leiden_labels.npy",
                "outputs/skill_leiden/skill_taxonomy.csv", "skill_id", "skill_name")
    return old, new


def suggest(side, old_dir):
    if side == "task":
        old_lab, old_names, new_lab, new_names = task_partitions(old_dir)
    else:
        (old_names, old_ids, old_c), (new_names, new_ids, new_c) = skill_centroids()
        sims = old_c @ new_c.T
    by_name = {key(v): k for k, v in old_names.items()}
    gold = pd.read_csv(ROOT / load_config()["gold_set"]["csv"])
    rows = []
    for g in gold.itertuples():
        expected = [x.strip() for x in str(getattr(g, COLUMN[side])).split(";") if x.strip() and x.strip() != "nan"]
        picks, detail = [], []
        for name in expected:
            old_id = by_name.get(key(name))
            if old_id is None:
                detail.append(f"{name}: not an old topic name")
                continue
            if side == "task":
                members = new_lab[old_lab == old_id]
                members = members[pd.Series(members).isin(list(new_names)).to_numpy()]  # drop noise / excluded
                share = pd.Series(members).value_counts(normalize=True)
                top = [(new_names[t], f"{float(v):.0%} of its statements") for t, v in share.head(3).items()]
            else:
                if old_id not in old_ids:
                    detail.append(f"{name}: no statements")
                    continue
                row = sims[old_ids.index(old_id)]
                top = [(new_names[new_ids[j]], f"cosine {row[j]:.3f}") for j in np.argsort(-row)[:3]]
            if top:
                picks.append(top[0][0])
            detail.append(f"{name} -> " + "; ".join(f"{n} ({v})" for n, v in top))
        rows.append({"initiative_id": g.initiative_id, "initiative_name": g.initiative_name,
                     f"old_{COLUMN[side]}": getattr(g, COLUMN[side]), "overlap": " || ".join(detail),
                     "confirmed": "; ".join(dict.fromkeys(picks)), "reviewed": "", "note": ""})
    out = sheet_path(side)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Wrote {out}: {len(rows)} initiatives. 'overlap' shows where each old topic's statements went; "
          "confirm or edit 'confirmed' (new topic names, ';'-separated), set reviewed = yes, then --apply.")


def apply(side):
    sheet = pd.read_csv(sheet_path(side), dtype={"confirmed": str, "reviewed": str, "note": str}).fillna("")
    names = (set(pd.read_csv(ROOT / "data/own_tasks/task_taxonomy.csv")["name"]) if side == "task"
             else set(pd.read_csv(ROOT / "outputs/skill_leiden/skill_taxonomy.csv")["skill_name"]))
    bad = [(r.initiative_id, t.strip()) for r in sheet.itertuples() for t in r.confirmed.split(";")
           if t.strip() and t.strip() not in names]
    if bad:
        sys.exit("Not topic names in the new taxonomy (fix the spelling): " + "; ".join(f"#{i}: {t}" for i, t in bad))
    src = NEW_GOLD if NEW_GOLD.exists() else ROOT / load_config()["gold_set"]["csv"]
    gold = pd.read_csv(src)
    m = sheet.set_index("initiative_id")
    gold[f"previous_{COLUMN[side]}"] = gold[COLUMN[side]]
    gold[COLUMN[side]] = gold["initiative_id"].map(m["confirmed"])
    gold[f"reviewed_{side}"] = gold["initiative_id"].map(m["reviewed"]).replace("", "no")
    gold.to_csv(NEW_GOLD, index=False)
    print(f"Wrote {NEW_GOLD} from {src.name}: {side} column replaced "
          f"({(gold[f'reviewed_{side}'] == 'yes').sum()} of {len(gold)} reviewed, "
          f"{(gold[COLUMN[side]].fillna('') == '').sum()} without a {side})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--side", choices=list(COLUMN), required=True)
    ap.add_argument("--old", type=Path, help="task side: the archived taxonomy folder (outputs/archive/own_tasks_<name>)")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.apply:
        apply(a.side)
    else:
        if a.side == "task" and not a.old:
            sys.exit("--old outputs/archive/own_tasks_<name> is needed for the task side")
        suggest(a.side, a.old)

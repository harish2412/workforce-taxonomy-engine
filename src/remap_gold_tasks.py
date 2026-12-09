"""Phase 8 prep: map the gold set's expected tasks (Section A Team 2 task names) onto the same-corpus task topics.

The 30 initiatives and their expected skills stay unchanged. Each expected Section A task is matched to the
nearest own task topics by centroid similarity (same Qwen space, no GPU), and a person confirms or edits the
suggestion (about 15 minutes) before the new gold file is written.

    python src/remap_gold_tasks.py            # writes outputs/review/gold_task_remap.csv (suggestion 1 prefilled)
    # edit confirmed_tasks where the suggestion is wrong (own topic names, separated by ";"), fill reviewed = yes
    python src/remap_gold_tasks.py --apply    # writes outputs/gold_set_own_tasks.csv
Then set gold_set.csv in config.yaml to outputs/gold_set_own_tasks.csv while evaluating the own task taxonomy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "outputs/gold_set_revised.csv"
SHEET = ROOT / "outputs/review/gold_task_remap.csv"
NEW_GOLD = ROOT / "outputs/gold_set_own_tasks.csv"
SECTION_A = (ROOT / "data/section_a_tasks/task_taxonomy.csv", ROOT / "data/section_a_tasks/task_statements.csv",
             ROOT / "data/processed/section_a_task_embeddings.npy")
OWN = (ROOT / "data/own_tasks/task_taxonomy.csv", ROOT / "data/own_tasks/task_statements.csv",
       ROOT / "data/processed/own_task_embeddings.npy")
N_SUGGEST = 3


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def centroids(tax_csv, stm_csv, emb_npy):
    tax, stm, emb = pd.read_csv(tax_csv, dtype={"task_id": str}), pd.read_csv(stm_csv, dtype={"task_id": str}), unit(np.load(emb_npy))
    names, vecs = [], []
    for r in tax.itertuples():
        idx = np.flatnonzero(stm["task_id"].to_numpy() == r.task_id)
        if len(idx):
            names.append(r.name)
            vecs.append(unit(emb[idx].mean(0)))
    return names, np.stack(vecs)


def suggest():
    for p in OWN:
        if not p.exists():
            sys.exit(f"{p} missing: run src/task_taxonomy.py export first.")
    a_names, a_vecs = centroids(*SECTION_A)
    o_names, o_vecs = centroids(*OWN)
    a_pos = {" ".join(n.lower().split()): i for i, n in enumerate(a_names)}
    gold = pd.read_csv(GOLD)
    rows = []
    for g in gold.itertuples():
        expected = [t.strip() for t in str(g.expected_tasks).split(";") if t.strip()]
        found = [a_pos[k] for k in (" ".join(t.lower().split()) for t in expected) if k in a_pos]
        row = {"initiative_id": g.initiative_id, "initiative_name": g.initiative_name, "section_a_tasks": g.expected_tasks}
        if found:
            sims = o_vecs @ unit(a_vecs[found].mean(0))
            order = np.argsort(-sims)[:N_SUGGEST]
            for i, j in enumerate(order, 1):
                row[f"suggestion_{i}"] = o_names[j]
                row[f"similarity_{i}"] = round(float(sims[j]), 3)
            row["confirmed_tasks"] = o_names[order[0]]
        else:
            row["confirmed_tasks"] = ""
        row["reviewed"] = ""
        row["note"] = "" if found else "Section A task name not found: choose by hand"
        rows.append(row)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(SHEET, index=False)
    print(f"Wrote {SHEET}: {len(rows)} initiatives. Check confirmed_tasks against suggestions 1-3 and the initiative "
          "text; edit where wrong, set reviewed = yes, then run --apply.")


def apply():
    sheet = pd.read_csv(SHEET, dtype={"confirmed_tasks": str, "reviewed": str, "note": str}).fillna("")
    own = set(pd.read_csv(OWN[0])["name"])
    bad = [(r.initiative_id, t) for r in sheet.itertuples() for t in str(r.confirmed_tasks).split(";")
           if t.strip() and t.strip() not in own]
    if bad:
        sys.exit("Not own task topic names (fix the spelling): " + "; ".join(f"#{i}: {t}" for i, t in bad))
    gold = pd.read_csv(GOLD)
    m = sheet.set_index("initiative_id")
    gold["section_a_expected_tasks"] = gold["expected_tasks"]
    gold["expected_tasks"] = gold["initiative_id"].map(m["confirmed_tasks"])
    gold["reviewed"] = gold["initiative_id"].map(m["reviewed"]).replace("", "no")
    gold.to_csv(NEW_GOLD, index=False)
    print(f"Wrote {NEW_GOLD} ({(gold['reviewed'] == 'yes').sum()} of {len(gold)} reviewed; "
          f"{(gold['expected_tasks'] == '').sum()} without a task)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    apply() if ap.parse_args().apply else suggest()

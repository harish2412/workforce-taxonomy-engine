"""Leiden resolution sweep: choose the topic count for a Leiden taxonomy the way k was chosen for k-means.

For each target topic count (20 to 200 by 10, the same grid as the k-means sweep) the Leiden resolution is
searched so the partition has that many topics (2+ statements), on the 10-nearest-neighbour cosine graph of the
Qwen3-Embedding-8B vectors. Every candidate is scored on:
  coverage     share of statements in topics with at least 5 members
  tiny topics  share of topics with fewer than 10 statements
  stability    mean ARI between the full-data partition and re-runs on 5 random 80% subsets
  persistence  share of topics that reappear in a subset re-run (best Jaccard >= 0.5), averaged
  silhouette   cosine, on a 5,000-statement sample
Selection rule (one-standard-deviation rule), the same on both sides: among candidates with coverage of at least
95%, under 10% tiny topics and stability of at least 0.5, score each by the mean of stability ARI and persistence,
find the best score, and take the SMALLEST topic count whose score is within one standard deviation of the
best candidate's re-run ARI (stability_ari_sd). Differences smaller than that are run-to-run noise, so the
simpler taxonomy wins. The standard deviation is used rather than the standard error (sd / sqrt(5)) because
each candidate is a single Leiden partition, and neighbouring grid points differ by more than the standard error
(task side: 0.613 at 121 topics, 0.556 at 130), so the standard error understates the noise.
History: the first rule took the highest silhouette, as the k-means sweep did, but Leiden's silhouette rises
steadily with the topic count, so it only picked the top of the grid. The second rule took the highest stability
score; on the Gemini skill sweep that also landed on the grid edge (200 topics, 0.708) by a margin (0.012 over 130
topics) smaller than one re-run standard deviation (0.023). All three picks are recorded in the choice file.

    python src/leiden_sweep.py --side task            # own task statements (5,480)
    python src/leiden_sweep.py --side skill_gemini    # Gemini v3 skill statements (the final skill taxonomy)
    python src/leiden_sweep.py --side skill           # Rule + NLP skill statements (4,974; kept as the ablation)
    python src/leiden_sweep.py --side task --targets 40 50 60 70   # a narrower grid
CPU only (minutes). Writes outputs/eval/leiden_sweep_<side>.csv and outputs/eval/leiden_choice_<side>.json, and
the chosen partition to data/processed/<side>_leiden_labels_n<n>.npy (every candidate's labels are kept too).
For the task side the chosen labels are also written where src/task_taxonomy.py looks for them, with
outputs/own_tasks/chosen_k.json set to Leiden, so `task_taxonomy.py name` etc. continue from here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, silhouette_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_clustering import (KNN, MIN_COVERED, N_SUBSETS, SEED, SUBSET_SHARE, TINY, knn_graph, leiden,  # noqa: E402
                                match_resolution, n_topics, persistence, unit)

ROOT = Path(__file__).resolve().parents[1]
EMB = {"task": ROOT / "data/processed/own_task_embeddings.npy",
       "skill": ROOT / "data/processed/embeddings.npy",                 # Rule + NLP statements (ablation)
       "skill_gemini": ROOT / "data/processed/gemini_embeddings.npy"}   # Gemini v3 statements (final)
TARGETS = list(range(20, 201, 10))
MIN_COVERAGE, MAX_TINY_SHARE, MIN_ARI = 0.95, 0.10, 0.5


def labels_path(side: str, n: int) -> Path:
    return ROOT / f"data/processed/{side}_leiden_labels_n{n}.npy"


def renumber(labels):
    """Topic ids 0..n-1, largest topic first, so ids are stable for a given partition."""
    sizes = pd.Series(labels).value_counts()
    order = {c: i for i, c in enumerate(sizes.index)}
    return np.array([order[c] for c in labels])


def candidate(X, g, target, rng):
    res, got = match_resolution(g, target)
    lab = renumber(leiden(g, res))
    aris, pers = [], []
    for s in range(N_SUBSETS):
        idx = np.sort(rng.choice(len(X), int(SUBSET_SHARE * len(X)), replace=False))
        sub = leiden(knn_graph(X[idx]), res, seed=s + 1)
        aris.append(adjusted_rand_score(lab[idx], sub))
        pers.append(persistence(lab, sub, idx))
    sizes = pd.Series(lab).value_counts()
    row = {"target": target, "resolution": round(res, 4), "topics": n_topics(lab), "partitions": int(len(sizes)),
           "coverage": round(float(sizes[sizes >= MIN_COVERED].sum() / len(X)), 4),
           "tiny_share": round(float((sizes < TINY).sum() / len(sizes)), 4),
           "stability_ari": round(float(np.mean(aris)), 4), "stability_ari_sd": round(float(np.std(aris)), 4),
           "persistence": round(float(np.mean(pers)), 4),
           "silhouette": round(float(silhouette_score(X, lab, metric="cosine", sample_size=min(5000, len(X)),
                                                      random_state=SEED)), 4),
           "min_size": int(sizes.min()), "median_size": float(sizes.median()), "max_size": int(sizes.max())}
    return row, lab


def choose(df):
    df = df.assign(stability_score=(df["stability_ari"] + df["persistence"]) / 2)
    ok = df[(df["coverage"] >= MIN_COVERAGE) & (df["tiny_share"] < MAX_TINY_SHARE) & (df["stability_ari"] >= MIN_ARI)]
    base = ok if len(ok) else df
    best = base.sort_values(["stability_score", "silhouette"], ascending=False).iloc[0]
    sd = float(best["stability_ari_sd"])
    threshold = float(best["stability_score"]) - sd
    pick = base[base["stability_score"] >= threshold].sort_values("topics").iloc[0]
    by_silhouette = base.sort_values(["silhouette", "stability_ari"], ascending=False).iloc[0]
    return pick, bool(len(ok)), ok["target"].tolist(), int(by_silhouette["topics"]), int(best["topics"]), threshold


def main(side, targets=None, choose_only=False):
    out = ROOT / f"outputs/eval/leiden_sweep_{side}.csv"
    if choose_only:
        return finish(side, pd.read_csv(out), out)
    X = unit(np.load(EMB[side]))
    g = knn_graph(X)
    rng = np.random.default_rng(SEED)
    print(f"{side}: {len(X):,} statements, {KNN}-NN graph; targets {targets or TARGETS}")
    rows = []
    for t in targets or TARGETS:
        row, lab = candidate(X, g, t, rng)
        np.save(labels_path(side, row["topics"]), lab)
        rows.append(row)
        print(f"  n={row['topics']:3d} (target {t:3d}, resolution {row['resolution']:.3f})  ARI {row['stability_ari']:.3f}  "
              f"persistence {row['persistence']:.3f}  silhouette {row['silhouette']:.4f}  "
              f"coverage {row['coverage']:.1%}  tiny {row['tiny_share']:.1%}")
    df = pd.DataFrame(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    finish(side, df, out)


def finish(side, df, out):
    pick, rule_met, passing, sil_pick, max_pick, threshold = choose(df)
    n = int(pick["topics"])
    choice = {"side": side, "method": "Leiden", "topics": n, "resolution": float(pick["resolution"]), "knn": KNN,
              "rule_met": rule_met, "passing_targets": passing, "silhouette": float(pick["silhouette"]),
              "stability_ari": float(pick["stability_ari"]), "persistence": float(pick["persistence"]),
              "stability_score": float((pick["stability_ari"] + pick["persistence"]) / 2),
              "rule": "smallest topic count whose mean(stability ARI, persistence) is within one re-run SD of the best",
              "threshold": round(threshold, 4), "max_stability_pick": max_pick, "silhouette_rule_pick": sil_pick, "labels": str(labels_path(side, n).relative_to(ROOT))}
    (ROOT / f"outputs/eval/leiden_choice_{side}.json").write_text(json.dumps(choice, indent=2))
    if side == "task":
        lab = np.load(labels_path(side, n))
        np.save(ROOT / f"data/processed/own_task_labels_leiden_k{n}.npy", lab)
        chosen = ROOT / "outputs/own_tasks/chosen_k.json"
        chosen.parent.mkdir(parents=True, exist_ok=True)
        chosen.write_text(json.dumps({"k": n, "method": "Leiden", "resolution": float(pick["resolution"]),
                                      "source": "leiden_sweep"}))
    print(f"\nPassing the gates (coverage >= {MIN_COVERAGE:.0%}, tiny < {MAX_TINY_SHARE:.0%}, ARI >= {MIN_ARI}): "
          f"{passing or 'none'}")
    print(f"Best stability score at {max_pick} topics; within one SD means a score of at least {threshold:.3f}")
    print(f"Chosen: {n} topics, the smallest within one SD of the best (resolution {pick['resolution']:.3f}; ARI {pick['stability_ari']:.3f}, "
          f"persistence {pick['persistence']:.3f}, silhouette {pick['silhouette']:.4f}); "
          f"the max-stability rule would pick {max_pick}, the silhouette rule {sil_pick}"
          + ("" if rule_met else "  [no candidate passed every gate: best silhouette overall]"))
    print(f"Saved {out} and outputs/eval/leiden_choice_{side}.json")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--side", choices=list(EMB), required=True)
    ap.add_argument("--targets", type=int, nargs="*")
    ap.add_argument("--choose-only", action="store_true", help="re-apply the selection rule to an existing sweep")
    a = ap.parse_args()
    main(a.side, a.targets, a.choose_only)

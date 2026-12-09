"""Clustering method comparison (Sprint 3: "compare at least two"): k-means vs Leiden at the same topic count.

Both methods cluster the same unit-normalised Qwen3-Embedding-8B vectors.
  k-means  scikit-learn, n_init=10
  Leiden   graph of each statement's 10 nearest neighbours (cosine, symmetrised, weighted by similarity),
           RB-configuration quality; the resolution is searched so the topic count matches k-means
Measures, fixed before the runs (the same gates Section A Team 1 used):
  coverage     share of statements in topics with at least 5 members (no noise label in either method)
  stability    mean ARI between the full-data labels and labels from 5 re-runs on random 80% subsets
               (compared on the subset's statements)
  persistence  share of full-data topics that reappear in a subset run (best Jaccard overlap >= 0.5),
               averaged over the 5 subsets
  silhouette   cosine, on a 5,000-statement sample
  tiny topics  topics with fewer than 10 statements
plus the ARI between the two methods' full-data partitions (how different they really are).

    python src/compare_clustering.py --side skill_gemini     # final skill taxonomy (Gemini v3), matched to 130 topics
    python src/compare_clustering.py --side skill            # Rule + NLP skill embeddings, matched to 107 topics
    python src/compare_clustering.py --side task             # own task embeddings, matched to the chosen k
    python src/compare_clustering.py --side task --k 120     # another topic count
Needs: pip install leidenalg igraph   (CPU only; minutes)

Writes outputs/eval/clustering_method_comparison.csv (one row per side and method; re-runs replace that side's
rows). It never writes labels: the final partitions come from src/leiden_sweep.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.neighbors import NearestNeighbors

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/eval/clustering_method_comparison.csv"
SIDES = {
    "skill": {"emb": ROOT / "data/processed/embeddings.npy",
              "final_labels": ROOT / "data/processed/topic_labels_k100_refined.npy"},
    "skill_gemini": {"emb": ROOT / "data/processed/gemini_embeddings.npy",
                     "final_labels": ROOT / "data/processed/skill_leiden_labels.npy",
                     "choice": ROOT / "outputs/eval/leiden_choice_skill_gemini.json"},
    "task": {"emb": ROOT / "data/processed/own_task_embeddings.npy",
             "chosen": ROOT / "outputs/own_tasks/chosen_k.json"},
}
KNN = 10
N_SUBSETS, SUBSET_SHARE = 5, 0.8
MIN_COVERED, TINY, PERSIST_JACCARD = 5, 10, 0.5
SEED = 42


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=1, keepdims=True), 1e-12, None)


def knn_graph(X, k=KNN):
    import igraph as ig

    nn = NearestNeighbors(n_neighbors=k + 1, metric="cosine").fit(X)
    dist, idx = nn.kneighbors(X)
    w = {}
    for i in range(len(X)):
        for d, j in zip(dist[i, 1:], idx[i, 1:]):
            a, b = (i, int(j)) if i < j else (int(j), i)
            w[(a, b)] = max(w.get((a, b), 0.0), 1.0 - float(d))
    g = ig.Graph(n=len(X), edges=list(w), directed=False)
    g.es["weight"] = [max(v, 1e-6) for v in w.values()]
    return g


def leiden(g, resolution, seed=SEED):
    import leidenalg

    part = leidenalg.find_partition(g, leidenalg.RBConfigurationVertexPartition, weights="weight",
                                    resolution_parameter=resolution, seed=seed, n_iterations=-1)
    return np.array(part.membership)


def n_topics(labels, min_size=2):
    return int((pd.Series(labels).value_counts() >= min_size).sum())


def match_resolution(g, target, lo=0.01, hi=50.0, steps=30):
    """Resolution whose Leiden partition has the topic count closest to target (topics of 2+ statements)."""
    best = None
    for _ in range(steps):
        mid = float(np.sqrt(lo * hi))
        n = n_topics(leiden(g, mid))
        if best is None or abs(n - target) < abs(best[1] - target):
            best = (mid, n)
        if n == target:
            break
        lo, hi = (mid, hi) if n < target else (lo, mid)
    return best


def persistence(full, sub, idx):
    """Share of full-data topics with a counterpart (Jaccard >= 0.5) in the subset partition."""
    f = pd.Series(full[idx])
    s = pd.Series(sub)
    sets_s = {c: set(np.flatnonzero(s.values == c)) for c in s.unique()}
    hits = []
    for c in f.unique():
        a = set(np.flatnonzero(f.values == c))
        if len(a) < 2:
            continue
        hits.append(max(len(a & b) / len(a | b) for b in sets_s.values()) >= PERSIST_JACCARD)
    return float(np.mean(hits)) if hits else float("nan")


def evaluate(name, X, labels, refit, extra=None):
    rng = np.random.default_rng(SEED)
    aris, pers = [], []
    for s in range(N_SUBSETS):
        idx = np.sort(rng.choice(len(X), int(SUBSET_SHARE * len(X)), replace=False))
        sub = refit(X[idx], s + 1)
        aris.append(adjusted_rand_score(labels[idx], sub))
        pers.append(persistence(labels, sub, idx))
        print(f"  {name} subset {s + 1}: ARI {aris[-1]:.3f}, persistence {pers[-1]:.3f}")
    sizes = pd.Series(labels).value_counts()
    return {"method": name, "topics": n_topics(labels), "statements": len(X),
            "coverage": round(float(sizes[sizes >= MIN_COVERED].sum() / len(X)), 4),
            "stability_ari": round(float(np.mean(aris)), 4), "stability_ari_sd": round(float(np.std(aris)), 4),
            "persistence": round(float(np.mean(pers)), 4),
            "silhouette": round(float(silhouette_score(X, labels, metric="cosine", sample_size=min(5000, len(X)),
                                                       random_state=SEED)), 4),
            "tiny_topics": int((sizes < TINY).sum()), "singletons": int((sizes == 1).sum()),
            "median_size": float(sizes.median()), "max_size": int(sizes.max()), **(extra or {})}


def run(side, k=None):
    cfg = SIDES[side]
    if not cfg["emb"].exists():
        sys.exit(f"{cfg['emb']} not found" + (" (run src/task_taxonomy.py embed first)" if side == "task" else ""))
    X = unit(np.load(cfg["emb"]))
    if k is None:
        if "choice" in cfg:
            k = int(json.loads(cfg["choice"].read_text())["topics"])
        elif side == "skill":
            k = len(set(np.load(cfg["final_labels"]).tolist()) - {-1})
        else:
            k = int(json.loads(cfg["chosen"].read_text())["k"])
    print(f"{side}: {X.shape[0]:,} statements, matching both methods to {k} topics")

    km = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit_predict(X)
    rows = [evaluate("k-means", X, km, lambda Z, s: KMeans(n_clusters=k, random_state=s, n_init=10).fit_predict(Z))]

    g = knn_graph(X)
    res, got = match_resolution(g, k)
    print(f"  Leiden resolution {res:.4f} gives {got} topics (target {k})")
    lab = leiden(g, res)
    rows.append(evaluate("Leiden", X, lab, lambda Z, s: leiden(knn_graph(Z), res, seed=s),
                         {"knn": KNN, "resolution": round(res, 4)}))
    cross = adjusted_rand_score(km, lab)
    for r in rows:
        r.update({"side": side, "target_topics": k, "ari_between_methods": round(float(cross), 4)})

    # how the finished taxonomy relates to both. The task side's final labels come from src/leiden_sweep.py and are
    # never overwritten here (an earlier version saved this run's Leiden labels over them).
    final_path = cfg.get("final_labels") or ROOT / f"data/processed/own_task_labels_leiden_k{k}.npy"
    if final_path.exists():
        final = np.load(final_path)
        keep = final >= 0
        for r, labels in zip(rows, (km, lab)):
            r["ari_vs_final_taxonomy"] = round(float(adjusted_rand_score(final[keep], labels[keep])), 4)

    df = pd.DataFrame(rows)
    old = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame()
    if len(old):
        old = old[old["side"] != side]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = pd.concat([old, df], ignore_index=True)
    lead = ["side", "method", "target_topics", "topics", "coverage", "stability_ari", "persistence", "silhouette",
            "tiny_topics"]
    out[lead + [c for c in out.columns if c not in lead]].to_csv(OUT, index=False)
    print("\n" + df[lead[1:] + ["ari_between_methods"]].to_string(index=False))
    print(f"\nSaved {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--side", choices=list(SIDES), required=True)
    ap.add_argument("--k", type=int)
    a = ap.parse_args()
    run(a.side, a.k)

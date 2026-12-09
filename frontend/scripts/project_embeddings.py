#!/usr/bin/env python3
"""CPU-only 2D/3D UMAP projection of the EXISTING Qwen3 embeddings, for the Semantic Explorer.

    cd frontend && npm run data:project     # creates frontend/.prep-venv (umap-learn) on first run

Reads the embedding arrays named in config.yaml (read-only, memory-mapped), never modifies them, never runs any
model, never changes cluster assignments. Writes frontend/public/data/projection_{skills,tasks}.json.
Rows are aligned 1:1 with the statement files (validated). UMAP distances are a visual aid only.
"""
import hashlib, json, sys, time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.decomposition import PCA
import umap

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parent
OUT = FRONTEND / "public" / "data"
SEED = 42
PARAMS = {"pca_components": 50, "n_neighbors": 15, "min_dist": 0.1, "metric": "cosine", "random_state": SEED}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def project(name, emb_rel, n_expected):
    p = ROOT / emb_rel
    x = np.load(p, mmap_mode="r")
    assert x.shape[0] == n_expected, f"{name}: {x.shape[0]} vectors vs {n_expected} statements"
    x = np.asarray(x, dtype=np.float32)
    x /= np.clip(np.linalg.norm(x, axis=1, keepdims=True), 1e-12, None)
    t0 = time.time()
    z = PCA(n_components=PARAMS["pca_components"], random_state=SEED).fit_transform(x)
    out = {}
    for dim in (2, 3):
        r = umap.UMAP(n_components=dim, n_neighbors=PARAMS["n_neighbors"], min_dist=PARAMS["min_dist"],
                      metric=PARAMS["metric"], random_state=SEED).fit_transform(z)
        r = (r - r.mean(0)) / r.std(0).max()
        out[f"d{dim}"] = np.round(r, 4).tolist()
    secs = round(time.time() - t0, 1)
    return out, {"source": emb_rel, "sha256": sha(p), "shape": list(x.shape), "seconds": secs}


def main():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    s_stm = pd.read_csv(ROOT / cfg["skills"]["statements_csv"])
    t_stm = pd.read_csv(ROOT / cfg["tasks"]["statements_csv"])
    meta = {"method": "PCA(50) then UMAP", "params": PARAMS, "umapVersion": umap.__version__,
            "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "note": "Dimensionality reduction for visual exploration only. Projected distances are not the "
                    "original cosine similarities; cluster labels come from the team's Leiden assignments, "
                    "not from this projection."}
    for name, emb_rel, ids in [("skills", cfg["skills"]["embeddings_npy"], s_stm["statement_id"].tolist()),
                               ("tasks", cfg["tasks"]["embeddings_npy"], t_stm["statement_id"].tolist())]:
        coords, info = project(name, emb_rel, len(ids))
        (OUT / f"projection_{name}.json").write_text(json.dumps(
            {**meta, **info, "ids": ids, **coords}, separators=(",", ":")))
        print(name, info)


if __name__ == "__main__":
    sys.exit(main())

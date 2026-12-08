"""Projected co-occurrence: which task topics and skill topics appear in the same postings?

Neither Section A team's postings overlap ours, so task presence is projected onto our own 400 postings:
every sentence of every posting is embedded with the same Qwen model and assigned to its nearest task
topic when it is as close as Section A's own statements usually are to that topic. Each posting then has
task topics (projected) and skill topics (extracted), and co-occurrence is the Jaccard of their posting sets.
The engine can blend it with the semantic signal (scoring.cooc_weight in config.yaml).

Works for whichever task taxonomy config.yaml points at (Team 2 today, Team 1 later).

    python src/cooccurrence.py --embed          # GPU (Explorer): split and embed posting sentences, once
    python src/cooccurrence.py --build          # any machine: assign, count, write the co-occurrence matrix
    python src/cooccurrence.py --build --percentile 30

Writes
  data/processed/posting_sentences.csv, posting_sentence_embeddings.npy   (from --embed)
  outputs/cooccurrence/task_skill_cooccurrence.npz   matrix aligned to the engine's tasks and skills
  outputs/cooccurrence/task_skill_cooccurrence.csv   top pairs with shared posting counts
  outputs/cooccurrence/posting_tasks_projected.csv   every assigned sentence (the evidence)
  outputs/review/task_projection_check_50.csv        50 random assignments to hand-check (correct / wrong)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import ROOT, InitiativeEngine, QueryEmbedder, load_config  # noqa: E402
from seniority import posting_topic_matrix  # noqa: E402

SENT_CSV = ROOT / "data/processed/posting_sentences.csv"
SENT_NPY = ROOT / "data/processed/posting_sentence_embeddings.npy"
OUT = ROOT / "outputs/cooccurrence"
NPZ = OUT / "task_skill_cooccurrence.npz"
MIN_WORDS, MAX_WORDS = 5, 60


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?;])\s+|\n+|\s*[•·▪●◦•]\s*", str(text))
    out = []
    for p in parts:
        p = " ".join(p.strip(" -*–—\t").split())
        if MIN_WORDS <= len(p.split()) <= MAX_WORDS:
            out.append(p)
    return list(dict.fromkeys(out))


def embed():
    cfg = load_config()
    qe = QueryEmbedder(cfg)
    if not qe.gpu_available():
        sys.exit("No GPU visible: run --embed on an Explorer GPU node.")
    posts = pd.read_csv(ROOT / "data/raw/sample_postings.csv")
    rows = [{"job_id": r.job_id, "sentence": s} for r in posts.itertuples() for s in split_sentences(r.description)]
    df = pd.DataFrame(rows)
    print(f"{len(df):,} sentences from {df['job_id'].nunique()} postings; embedding...")
    vecs = qe.encode_raw(df["sentence"].tolist())
    SENT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SENT_CSV, index=False)
    np.save(SENT_NPY, vecs.astype(np.float16))
    print(f"Saved {SENT_CSV} and {SENT_NPY} {vecs.shape}")


def member_threshold(eng: InitiativeEngine, percentile: float) -> float:
    """Percentile of Section A statements' similarity to their own task centroid: a sentence assigned at this
    level is as close to the topic as a typical member statement."""
    sims = [eng.task_emb[idx] @ eng.task_vecs[i] for i, idx in enumerate(eng.task_members.values())]
    return float(np.percentile(np.concatenate(sims), percentile))


def build(percentile: float, seed: int = 0):
    if not (SENT_CSV.exists() and SENT_NPY.exists()):
        sys.exit("Posting sentences not embedded yet: run `python src/cooccurrence.py --embed` on a GPU node.")
    cfg = load_config()
    eng = InitiativeEngine(cfg)
    sents = pd.read_csv(SENT_CSV)
    V = np.load(SENT_NPY).astype(np.float32)
    V /= np.clip(np.linalg.norm(V, axis=1, keepdims=True), 1e-12, None)
    if len(V) != len(sents):
        sys.exit("Sentence file and embeddings do not match; re-run --embed.")

    th = member_threshold(eng, percentile)
    S = V @ eng.task_vecs.T
    best = S.argmax(1)
    best_sim = S[np.arange(len(S)), best]
    keep = best_sim >= th
    assigned = sents[keep].copy()
    assigned["task_id"] = eng.tasks["task_id"].to_numpy()[best[keep]]
    assigned["task"] = eng.tasks["task"].to_numpy(dtype=object)[best[keep]]
    assigned["similarity"] = best_sim[keep].round(3)
    print(f"Threshold {th:.3f} ({percentile:g}th percentile of Section A members' similarity); "
          f"{keep.sum():,} of {len(S):,} sentences assigned to a task topic, in "
          f"{assigned['job_id'].nunique()} postings")

    # posting x task (projected) and posting x skill (extracted)
    task_ids = eng.tasks["task_id"].tolist()
    skill_ids = eng.skills["topic_id"].tolist()
    PT = pd.crosstab(assigned["job_id"], assigned["task_id"]).clip(upper=1).reindex(columns=task_ids, fill_value=0)
    X, _, _ = posting_topic_matrix()
    PS = X.reindex(columns=skill_ids, fill_value=0).clip(upper=1)
    postings = sorted(set(PT.index) | set(PS.index))
    PT = PT.reindex(postings, fill_value=0).to_numpy(float)
    PS = PS.reindex(postings, fill_value=0).to_numpy(float)
    inter = PT.T @ PS
    union = PT.sum(0)[:, None] + PS.sum(0)[None, :] - inter
    jac = np.where(union > 0, inter / np.maximum(union, 1), 0.0)

    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(NPZ, jaccard=jac, shared=inter, task_ids=np.array(task_ids, dtype=object),
             skill_ids=np.array(skill_ids), threshold=th, percentile=percentile, allow_pickle=True)
    assigned.to_csv(OUT / "posting_tasks_projected.csv", index=False)
    rows = []
    for i, tid in enumerate(task_ids):
        for j in np.argsort(-jac[i])[:10]:
            if inter[i, j] == 0:
                break
            rows.append({"task_id": tid, "task": eng.tasks["task"].iloc[i], "skill_topic_id": skill_ids[j],
                         "skill": eng.skills["skill"].iloc[j], "jaccard": round(float(jac[i, j]), 3),
                         "shared_postings": int(inter[i, j]), "task_postings": int(PT[:, i].sum()),
                         "skill_postings": int(PS[:, j].sum()), "semantic": round(float(eng.task_skill[i, j]), 3)})
    pd.DataFrame(rows).to_csv(OUT / "task_skill_cooccurrence.csv", index=False)

    review = ROOT / "outputs/review"
    review.mkdir(parents=True, exist_ok=True)
    sample = assigned.sample(min(50, len(assigned)), random_state=seed)
    sample.assign(verdict="", note="")[["job_id", "sentence", "task", "similarity", "verdict", "note"]].to_csv(
        review / "task_projection_check_50.csv", index=False)

    covered = (PT.sum(0) > 0).sum()
    print(f"Task topics found in at least one posting: {covered} of {len(task_ids)}; "
          f"task-skill pairs with shared postings: {int((inter > 0).sum()):,}")
    print(f"Saved -> {OUT}  (hand-check sheet: outputs/review/task_projection_check_50.csv)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embed", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--percentile", type=float, default=25.0)
    a = ap.parse_args()
    if a.embed:
        embed()
    if a.build:
        build(a.percentile)
    if not (a.embed or a.build):
        ap.print_help()

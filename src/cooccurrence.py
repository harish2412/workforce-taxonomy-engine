"""Task-skill co-occurrence: which task topics and skill topics appear in the same postings?

Two modes.
  --direct  (primary, same-corpus) the task taxonomy built from our own 400 postings
            (src/task_extraction.py + src/task_taxonomy.py) shares posting IDs with the skill side, so each
            posting's task topics are read straight from its extracted task statements.
  --embed/--build  (secondary, cross-corpus) for a task taxonomy from other postings (Section A):

task presence is projected onto our own 400 postings: every sentence of every posting is embedded with the same Qwen model and assigned to its nearest task
topic when it is as close as Section A's own statements usually are to that topic. Each posting then has
task topics (projected) and skill topics (extracted), and co-occurrence is the Jaccard of their posting sets.
The engine can blend it with the semantic signal (scoring.cooc_weight in config.yaml).

Works for whichever task taxonomy config.yaml points at (same-corpus tasks; Section A Team 2 as a comparison).

    python src/cooccurrence.py --direct --weight 0.3   # same-corpus tasks (config tasks: data/own_tasks/...)
    python src/cooccurrence.py --embed          # GPU (Explorer): split and embed posting sentences, once
    python src/cooccurrence.py --build          # any machine: assign, count, write the co-occurrence matrix
    python src/cooccurrence.py --build --percentile 30

Writes
  data/processed/posting_sentences.csv, posting_sentence_embeddings.npy   (from --embed)
  outputs/cooccurrence/task_skill_cooccurrence.npz   matrix aligned to the engine's tasks and skills
  outputs/cooccurrence/task_skill_cooccurrence.csv   top pairs with shared posting counts
  outputs/cooccurrence/posting_tasks_projected.csv   every assigned sentence (the evidence)
  outputs/review/task_projection_check_50.csv        50 random assignments to hand-check (correct / wrong)
  --direct: outputs/cooccurrence/own_task_skill_cooccurrence.npz and outputs/own_tasks/task_skill_mapping.csv
  (every task-skill pair: semantic, co-occurrence, shared postings, blended affinity at --weight, rank);
  point scoring.cooccurrence_npz at the .npz to use it in the engine.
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
DIRECT_NPZ = OUT / "own_task_skill_cooccurrence.npz"
MAPPING = ROOT / "outputs/own_tasks/task_skill_mapping.csv"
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

def jaccard(PT: pd.DataFrame, PS: pd.DataFrame):
    """Posting x task and posting x skill presence (0/1) -> Jaccard and shared-posting counts, task x skill."""
    postings = sorted(set(PT.index) | set(PS.index))
    A = PT.reindex(postings, fill_value=0).to_numpy(float)
    B = PS.reindex(postings, fill_value=0).to_numpy(float)
    inter = A.T @ B
    union = A.sum(0)[:, None] + B.sum(0)[None, :] - inter
    return np.where(union > 0, inter / np.maximum(union, 1), 0.0), inter, A, B


def build_direct(weight: float):
    cfg = load_config()
    eng = InitiativeEngine(cfg)
    stm = eng.task_stm
    if "posting_id" not in stm.columns or not str(cfg["tasks"]["statements_csv"]).startswith("data/own_tasks"):
        sys.exit("config.yaml tasks: must point at data/own_tasks/ (run src/task_taxonomy.py export first).")
    task_ids = eng.tasks["task_id"].tolist()
    skill_ids = eng.skills["topic_id"].tolist()
    t = stm.assign(posting=stm["posting_id"].astype(str))
    PT = pd.crosstab(t["posting"], t["task_id"]).clip(upper=1).reindex(columns=task_ids, fill_value=0)
    X, _, _ = posting_topic_matrix()
    X.index = X.index.astype(str)
    PS = X.reindex(columns=skill_ids, fill_value=0).clip(upper=1)
    shared_ids = set(PT.index) & set(PS.index)
    print(f"Postings with tasks {len(PT)}, with skills {len(PS)}, both {len(shared_ids)}")
    jac, inter, A, B = jaccard(PT, PS)

    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(DIRECT_NPZ, jaccard=jac, shared=inter, task_ids=np.array(task_ids, dtype=object),
             skill_ids=np.array(skill_ids), threshold=np.nan, percentile=np.nan, allow_pickle=True)
    eng.cooc = eng._load_cooccurrence_from(DIRECT_NPZ)
    final = eng.affinity(weight)
    rows = []
    for i, tid in enumerate(task_ids):
        order = np.argsort(-final[i])
        for rank, j in enumerate(order, 1):
            rows.append({"task_topic_id": tid, "task_topic_name": eng.tasks["task"].iloc[i],
                         "skill_topic_id": skill_ids[j], "skill_topic_name": eng.skills["skill"].iloc[j],
                         "semantic_score": round(float(eng.task_skill_sem[i, j]), 4),
                         "cooccurrence_score": round(float(jac[i, j]), 4), "shared_posting_count": int(inter[i, j]),
                         "task_postings": int(A[:, i].sum()), "skill_postings": int(B[:, j].sum()),
                         "final_affinity": round(float(final[i, j]), 4), "cooc_weight": weight, "rank": rank})
    MAPPING.parent.mkdir(parents=True, exist_ok=True)
    m = pd.DataFrame(rows)
    m.to_csv(MAPPING, index=False)
    top = m[m["rank"] <= 3]
    print(f"Pairs with shared postings: {int((inter > 0).sum()):,} of {inter.size:,}; "
          f"top-3 pairs backed by at least one shared posting: {(top['shared_posting_count'] > 0).mean():.1%}")
    print(f"Saved {DIRECT_NPZ}\nSaved {MAPPING} ({len(m):,} rows, blended at cooc_weight = {weight})")
    print("To use it in the engine: scoring.cooccurrence_npz: outputs/cooccurrence/own_task_skill_cooccurrence.npz")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embed", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--percentile", type=float, default=25.0)
    ap.add_argument("--direct", action="store_true", help="same-corpus tasks: read task topics per posting")
    ap.add_argument("--weight", type=float, default=None,
                    help="cooc_weight for the blended column (--direct; default: scoring.cooc_weight in config.yaml)")
    a = ap.parse_args()
    if a.direct:
        build_direct(a.weight if a.weight is not None else (load_config()["scoring"].get("cooc_weight") or 0.3))
    if a.embed:
        embed()
    if a.build:
        build(a.percentile)
    if not (a.embed or a.build or a.direct):
        ap.print_help()

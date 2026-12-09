"""Test query set: does the engine say "supported", "partial" or "out of scope" when it should?

30 hand-written initiatives in data/eval/test_queries.csv (12 supported, 8 partial: part of the work is in our
postings and part is not, 10 clearly out of scope), plus the 30 gold initiatives as further supported cases.
The labels are human judgment and should be reviewed. LLM decomposition is off, so every run is the same.

Status rule, fixed before the first run. t = the engine's weak-match threshold (5th percentile of the gold set's
top task scores, the same number the demo uses); n = how many of the top 5 tasks score at least t.
  out_of_scope   the best task scores below t
  partial        exactly one of the top 5 tasks clears t
  supported      two or more of the top 5 tasks clear t
Reported: 3-way accuracy with its confusion matrix, 2-way accuracy (in scope = supported or partial, vs out of
scope: the hallucination guard), and the AUC of the top task score for in scope vs out of scope.

    python src/evaluate_test_queries.py --embed   # GPU, once: embeds the 30 new initiatives into the query cache
    python src/evaluate_test_queries.py           # any machine
Writes outputs/eval/test_queries_results.csv and test_queries_report.txt.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import InitiativeEngine, MissingEmbedding, load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "data/eval/test_queries.csv"
RESULTS = ROOT / "outputs/eval/test_queries_results.csv"
REPORT = ROOT / "outputs/eval/test_queries_report.txt"
STATUSES = ["supported", "partial", "out_of_scope"]


def load_queries(cfg) -> pd.DataFrame:
    q = pd.read_csv(QUERIES).assign(source="test set")
    gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
    g = pd.DataFrame({"query_id": "G" + gold["initiative_id"].astype(str).str.zfill(2),
                      "initiative": gold["initiative_name"], "expected_status": "supported",
                      "note": "gold set", "source": "gold set"})
    return pd.concat([q, g], ignore_index=True)


def status(task_scores, t) -> str:
    n = int((np.asarray(task_scores) >= t).sum())
    return "out_of_scope" if n == 0 else ("partial" if n == 1 else "supported")


def auc(pos, neg) -> float:
    pos, neg = np.asarray(pos), np.asarray(neg)
    if not len(pos) or not len(neg):
        return float("nan")
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


def main(embed=False):
    cfg = load_config()
    eng = InitiativeEngine(cfg)
    q = load_queries(cfg)
    if embed:
        eng.embedder.encode([t.strip() for t in q["initiative"]], allow_model=True)
        print(f"Embedded and cached {len(q)} initiatives -> {eng.embedder.cache_path}")
        eng = InitiativeEngine(cfg)  # re-calibrate with the cache in place
    t = eng.weak_task_score
    rows, skipped = [], []
    for r in q.itertuples():
        try:
            res = eng.run(r.initiative, use_llm=False, allow_model=False, top_tasks=5)
        except MissingEmbedding:
            skipped.append(r.query_id)
            continue
        scores = res["tasks"]["score"].to_numpy()
        rows.append({"query_id": r.query_id, "source": r.source, "initiative": r.initiative,
                     "expected_status": r.expected_status, "predicted_status": status(scores, t),
                     "top_task_score": round(float(scores[0]), 4), "tasks_above_threshold": int((scores >= t).sum()),
                     "top_task": res["tasks"]["task"].iloc[0], "top_skill": res["skills"]["skill"].iloc[0],
                     "note": r.note})
    if skipped:
        print(f"No cached embedding for {len(skipped)} initiatives ({' '.join(skipped[:8])}...): "
              "run with --embed on a GPU node first.")
    if not rows:
        sys.exit(1)
    df = pd.DataFrame(rows)
    df["correct"] = df["expected_status"] == df["predicted_status"]
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(RESULTS, index=False)

    def block(d, title):
        cm = pd.crosstab(pd.Categorical(d["expected_status"], STATUSES), pd.Categorical(d["predicted_status"], STATUSES),
                         rownames=["expected"], colnames=["predicted"], dropna=False)
        inn = d["expected_status"] != "out_of_scope"
        two = (inn == (d["predicted_status"] != "out_of_scope")).mean()
        out = d[~inn]
        return [f"{title} ({len(d)} initiatives)",
                f"  3-way status accuracy: {d['correct'].mean():.1%}",
                f"  2-way in scope vs out of scope: {two:.1%}"
                + (f"; out-of-scope caught: {(out['predicted_status'] == 'out_of_scope').mean():.1%} of {len(out)}"
                   if len(out) else ""),
                f"  AUC of the top task score, in scope vs out of scope: "
                f"{auc(d.loc[inn, 'top_task_score'], d.loc[~inn, 'top_task_score']):.3f}",
                "", cm.to_string(), ""]

    lines = [f"Status rule: threshold t = {t:.3f} ({eng.weak_source}); out_of_scope if no top-5 task >= t, "
             "partial if exactly one, supported if two or more.", ""]
    lines += block(df[df["source"] == "test set"], "Test set")
    lines += block(df, "Test set + gold set")
    by = df[df["source"] == "test set"].groupby("expected_status")["top_task_score"].agg(["count", "mean", "min", "max"])
    lines += ["Top task score by expected status (test set):", by.round(3).to_string(), "",
              "Misclassified:", df[~df["correct"]][["query_id", "expected_status", "predicted_status",
                                                     "top_task_score", "initiative"]].to_string(index=False)]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nSaved {RESULTS} and {REPORT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embed", action="store_true")
    main(ap.parse_args().embed)

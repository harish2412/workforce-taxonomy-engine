"""Compare extractors on the 100-posting golden set: Rule + NLP, the earlier Gemini run, and the new
skills-only Gemini extractor (src/gemini_extraction.py --source golden).

Two ways to decide that a predicted skill matches a golden one:
  lexical (default, runs anywhere): same words after normalising, one contained in the other,
           or token overlap (Jaccard) >= 0.5
  semantic (--semantic, needs a GPU): Qwen3-Embedding-8B cosine >= 0.6, the method used in
           src/evaluate_extraction_quality.py, so numbers are comparable with Sprint 2

    python src/compare_extractors.py
    python src/compare_extractors.py --semantic        # on an Explorer GPU node
Writes outputs/eval/extractor_comparison.csv (summary) and extractor_comparison_per_posting.csv
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "data/golden_set/golden_dataset.xlsx"
RULE = ROOT / "data/golden_set/rule_nlp_extraction.xlsx"
GEMINI_OLD = ROOT / "data/golden_set/gemini_extraction.csv"
GEMINI_NEW = ROOT / "data/golden_set/gemini_structured_extraction.csv"
STOP = {"and", "or", "of", "the", "a", "an", "in", "to", "for", "with", "on", "skills", "skill", "ability"}


def _lines(x):
    return [s.strip() for s in str(x).split("\n") if s.strip() and str(x) != "nan"]


def load_all() -> dict:
    g = pd.read_excel(GOLDEN)
    gold = {str(r.job_id): _lines(r.Skills) for r in g.itertuples()}
    methods = {}
    if RULE.exists():
        r = pd.read_excel(RULE)
        methods["Rule + NLP v2.1"] = {str(x.job_id): _lines(x.Skills) for x in r.itertuples() if pd.notna(x.Skills)}
    if GEMINI_OLD.exists():
        o = pd.read_csv(GEMINI_OLD)
        o["job_id"] = o["job_id"].astype(str)
        methods["Gemini, Sprint 2 prompt"] = o.groupby("job_id")["skill_statement"].apply(list).to_dict()
    if GEMINI_NEW.exists():
        n = pd.read_csv(GEMINI_NEW)
        n["job_id"] = n["job_id"].astype(str)
        methods["Gemini skills-only extractor"] = n.groupby("job_id")["statement"].apply(list).to_dict()
        hi = n[n["confidence"] == "high"]
        methods["Gemini skills-only, high confidence"] = hi.groupby("job_id")["statement"].apply(list).to_dict()
    return gold, methods


def _tokens(s: str) -> set:
    words = re.findall(r"[a-z0-9+#.]+", s.lower())
    return {w.rstrip("s") if len(w) > 3 else w for w in words if w not in STOP}


def lexical_match(p: str, g: str) -> bool:
    a, b = " ".join(p.lower().split()), " ".join(g.lower().split())
    if a == b or (len(a) > 3 and a in b) or (len(b) > 3 and b in a):
        return True
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.5


def score(pred: list[str], gold: list[str], matcher) -> tuple[float, float]:
    m = [[matcher(i, j) for j in range(len(gold))] for i in range(len(pred))]
    matched_pred = sum(any(row) for row in m)
    matched_gold = sum(any(m[i][j] for i in range(len(pred))) for j in range(len(gold)))
    return matched_pred / len(pred), matched_gold / len(gold)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semantic", action="store_true")
    ap.add_argument("--threshold", type=float, default=0.6)
    a = ap.parse_args()
    gold, methods = load_all()
    if not methods:
        sys.exit("No extractor outputs found.")

    model = None
    if a.semantic:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("Qwen/Qwen3-Embedding-8B", device="cuda")

    rows, per = [], []
    for name, preds in methods.items():
        res = []
        for jid, g in gold.items():
            p = preds.get(jid)
            if not p or not g:
                continue
            if model is not None:
                import numpy as np
                P = model.encode(p, normalize_embeddings=True)
                G = model.encode(g, normalize_embeddings=True)
                S = P @ G.T
                matcher = lambda i, j, S=S: S[i, j] >= a.threshold  # noqa: E731
            else:
                matcher = lambda i, j, p=p, g=g: lexical_match(p[i], g[j])  # noqa: E731
            prec, rec = score(p, g, matcher)
            res.append((jid, len(p), prec, rec))
            per.append({"method": name, "job_id": jid, "predicted": len(p), "golden": len(g),
                        "precision": round(prec, 3), "recall": round(rec, 3)})
        if not res:
            continue
        d = pd.DataFrame(res, columns=["job_id", "n", "precision", "recall"])
        p_, r_ = d["precision"].mean(), d["recall"].mean()
        rows.append({"method": name, "postings": len(d), "skills_per_posting": round(d["n"].mean(), 1),
                     "precision": round(p_, 3), "recall": round(r_, 3),
                     "f1": round(2 * p_ * r_ / (p_ + r_), 3) if p_ + r_ else 0.0})

    summary = pd.DataFrame(rows)
    out = ROOT / "outputs/eval"
    out.mkdir(parents=True, exist_ok=True)
    suffix = "_semantic" if a.semantic else ""
    summary.to_csv(out / f"extractor_comparison{suffix}.csv", index=False)
    pd.DataFrame(per).to_csv(out / f"extractor_comparison_per_posting{suffix}.csv", index=False)
    mode = f"semantic (Qwen cosine >= {a.threshold})" if a.semantic else "lexical"
    print(f"Matching: {mode}; golden set: {len(gold)} postings\n")
    print(summary.to_string(index=False))
    if GEMINI_NEW.exists():
        n = pd.read_csv(GEMINI_NEW)
        print("\nGemini kept skills by evidence: " +
              ", ".join(f"{k} {v / len(n):.0%}" for k, v in n["grounded"].value_counts().items()))
        rej = GEMINI_NEW.with_name(GEMINI_NEW.stem + "_rejected.csv")
        if rej.exists():
            r = pd.read_csv(rej)
            print(f"Gemini items left out: {len(r):,} (" +
                  ", ".join(f"{k} {v}" for k, v in r["reason"].value_counts().head(6).items()) + ")")
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()

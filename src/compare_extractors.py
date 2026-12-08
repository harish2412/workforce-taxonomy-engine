"""Extractor bake-off on the 100 hand-labelled golden postings.

Candidates (each found automatically if its file exists):
  Rule + NLP v2.1                      data/golden_set/rule_nlp_extraction.xlsx
  Gemini, Sprint 2 prompt (unreviewed) data/golden_set/gemini_extraction.csv   (all rows, Review ignored, for fairness)
  Gemini skills-only, first run        data/golden_set/gemini_structured_extraction.csv
  every bake-off run                   data/golden_set/extraction_<variant>_<model>.csv
  union of the best Gemini candidate with Rule + NLP (no extra API calls)

Fair comparison:
  - every candidate is scored on the same postings (the ones all candidates and the golden set share)
  - per posting: precision = predicted skills matching a golden skill / predicted;
    recall = golden skills matched / golden; averaged over postings; F1 from the two averages
  - 95% intervals by resampling postings (2,000 bootstrap samples, seed 0), and a paired bootstrap of the
    F1 difference between the top two candidates
  - matching: lexical (default, any machine) or --semantic (Qwen3-Embedding-8B cosine >= 0.6, GPU; the
    method behind the Sprint 2 numbers)

Selection rule, fixed before the runs:
  1. candidates with mean precision >= 0.65 are eligible
  2. the eligible candidate with the highest F1 leads
  3. if the leader does not beat the runner-up (95% interval of the F1 difference includes 0), the simpler
     of the two wins (order of simplicity: Rule + NLP, Sprint 2, skills-only, v3 on Flash-Lite, larger models)

    python src/compare_extractors.py
    python src/compare_extractors.py --semantic          # Explorer GPU node
Writes outputs/eval/extractor_comparison[_semantic].csv, _per_posting, _by_family, and _decision.txt
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GD = ROOT / "data/golden_set"
GOLDEN = GD / "golden_dataset.xlsx"
STOP = {"and", "or", "of", "the", "a", "an", "in", "to", "for", "with", "on", "skills", "skill", "ability"}
MIN_PRECISION = 0.65
N_BOOT = 2000


def _lines(x):
    return [s.strip() for s in str(x).split("\n") if s.strip() and str(x) != "nan"]


def load_candidates():
    g = pd.read_excel(GOLDEN)
    gold = {str(r.job_id): _lines(r.Skills) for r in g.itertuples()}
    family = dict(zip(g["job_id"].astype(str), g["Job family"]))
    cands, simplicity = {}, {}
    rule = GD / "rule_nlp_extraction.xlsx"
    if rule.exists():
        r = pd.read_excel(rule)
        cands["Rule + NLP v2.1"] = {str(x.job_id): _lines(x.Skills) for x in r.itertuples() if pd.notna(x.Skills)}
        simplicity["Rule + NLP v2.1"] = 0
    old = GD / "gemini_extraction.csv"
    if old.exists():
        o = pd.read_csv(old)
        o["job_id"] = o["job_id"].astype(str)
        cands["Gemini Flash-Lite, Sprint 2 prompt"] = o.groupby("job_id")["skill_statement"].apply(list).to_dict()
        simplicity["Gemini Flash-Lite, Sprint 2 prompt"] = 1
    legacy = GD / "gemini_structured_extraction.csv"
    files = sorted(GD.glob("extraction_*.csv"))
    files = [f for f in files if not f.stem.endswith(("_rejected", "_partial", "_partial_rejected"))]
    if legacy.exists() and not any(f.stem == "extraction_strict_gemini-3-5-flash-lite" for f in files):
        files.insert(0, legacy)
    for f in files:
        d = pd.read_csv(f)
        if d.empty:
            continue
        d["job_id"] = d["job_id"].astype(str)
        variant = d["variant"].iloc[0] if "variant" in d else "strict"
        model = d["model"].iloc[0]
        label = {"strict": "skills-only", "v3": "v3", "sprint2": "Sprint 2 prompt, re-run"}.get(variant, variant)
        name = f"Gemini {model.replace('gemini-', '')}, {label}"
        cands[name] = d.groupby("job_id")["statement"].apply(list).to_dict()
        simplicity[name] = {"sprint2": 1, "strict": 2, "v3": 3}.get(variant, 4) + (0 if "lite" in model else 2)
    return gold, family, cands, simplicity


def _tokens(s: str) -> set:
    words = re.findall(r"[a-z0-9+#.]+", s.lower())
    return {w.rstrip("s") if len(w) > 3 else w for w in words if w not in STOP}


def lexical_match(p: str, g: str) -> bool:
    a, b = " ".join(p.lower().split()), " ".join(g.lower().split())
    if a == b or (len(a) > 3 and a in b) or (len(b) > 3 and b in a):
        return True
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.5


class SemanticMatcher:
    def __init__(self, texts, threshold):
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("Qwen/Qwen3-Embedding-8B", device="cuda")
        uniq = sorted(set(texts))
        vecs = model.encode(uniq, batch_size=64, normalize_embeddings=True, show_progress_bar=True)
        self.vec = dict(zip(uniq, vecs))
        self.th = threshold

    def __call__(self, p, g):
        return float(self.vec[p] @ self.vec[g]) >= self.th


def per_posting(pred: list[str], gold: list[str], match) -> tuple[float, float]:
    m = np.array([[match(a, b) for b in gold] for a in pred], dtype=bool)
    return m.any(1).mean(), m.any(0).mean()


def f1(p, r):
    return np.where(np.add(p, r) > 0, 2 * np.multiply(p, r) / np.maximum(np.add(p, r), 1e-12), 0.0) if np.ndim(p) else (2 * p * r / (p + r) if p + r else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semantic", action="store_true")
    ap.add_argument("--threshold", type=float, default=0.6)
    a = ap.parse_args()
    gold, family, cands, simplicity = load_candidates()
    if not cands:
        sys.exit("No extractor outputs found.")

    common = set(gold)
    for preds in cands.values():
        common &= {j for j, v in preds.items() if v}
    common = sorted(j for j in common if gold[j])

    # union candidate: best Gemini so far (by lexical F1 computed below) with Rule + NLP, added after scoring
    texts = [s for j in common for s in gold[j]] + [s for c in cands.values() for j in common for s in c.get(j, [])]
    match = SemanticMatcher(texts, a.threshold) if a.semantic else lexical_match

    scores = {}
    for name, preds in cands.items():
        scores[name] = np.array([per_posting(preds[j], gold[j], match) for j in common])

    gem = [n for n in scores if n.startswith("Gemini")]
    if gem and "Rule + NLP v2.1" in cands:
        best_gem = max(gem, key=lambda n: f1(*scores[n].mean(0)))
        uname = f"Union: {best_gem} + Rule + NLP"
        cands[uname] = {j: list(dict.fromkeys(cands[best_gem][j] + cands["Rule + NLP v2.1"][j])) for j in common}
        simplicity[uname] = 9
        scores[uname] = np.array([per_posting(cands[uname][j], gold[j], match) for j in common])

    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(common), size=(N_BOOT, len(common)))
    rows = []
    for name, s in scores.items():
        P, R = s[:, 0], s[:, 1]
        bp, br = P[idx].mean(1), R[idx].mean(1)
        bf = 2 * bp * br / np.clip(bp + br, 1e-9, None)
        rows.append({"method": name, "postings": len(common),
                     "skills_per_posting": round(np.mean([len(cands[name][j]) for j in common]), 1),
                     "precision": round(P.mean(), 3), "precision_ci": f"{np.percentile(bp, 2.5):.2f}-{np.percentile(bp, 97.5):.2f}",
                     "recall": round(R.mean(), 3), "recall_ci": f"{np.percentile(br, 2.5):.2f}-{np.percentile(br, 97.5):.2f}",
                     "f1": round(f1(P.mean(), R.mean()), 3), "f1_ci": f"{np.percentile(bf, 2.5):.2f}-{np.percentile(bf, 97.5):.2f}",
                     "eligible": P.mean() >= MIN_PRECISION, "simplicity": simplicity[name]})
    summary = pd.DataFrame(rows).sort_values("f1", ascending=False)

    # selection rule
    elig = summary[summary["eligible"]]
    lines = [f"Matching: {'semantic, Qwen cosine >= ' + str(a.threshold) if a.semantic else 'lexical'}; "
             f"{len(common)} postings shared by all candidates; rule: precision >= {MIN_PRECISION}, then F1."]
    winner = None
    if elig.empty:
        lines.append("No candidate reaches the precision floor; the highest F1 is reported but none is selected.")
    else:
        lead = elig.iloc[0]
        winner = lead["method"]
        if len(elig) > 1:
            second = elig.iloc[1]
            sa, sb = scores[lead["method"]], scores[second["method"]]
            fa = f1(sa[idx, 0].mean(1), sa[idx, 1].mean(1))
            fb = f1(sb[idx, 0].mean(1), sb[idx, 1].mean(1))
            diff = fa - fb
            lo, hi = np.percentile(diff, 2.5), np.percentile(diff, 97.5)
            lines.append(f"Leader: {lead['method']} (F1 {lead['f1']:.3f}); runner-up: {second['method']} "
                         f"(F1 {second['f1']:.3f}); F1 difference 95% interval {lo:+.3f} to {hi:+.3f}.")
            if lo <= 0:
                winner = min((lead, second), key=lambda r: r["simplicity"])["method"]
                lines.append(f"The difference is not clear, so the simpler candidate wins: {winner}.")
            else:
                lines.append(f"The leader is clearly better: {winner}.")
        else:
            lines.append(f"Only one eligible candidate: {winner}.")
    lines.append(f"SELECTED: {winner}")

    # by job family, for the winner and the baselines
    fam_rows = []
    for name in [n for n in [winner, "Rule + NLP v2.1", "Gemini Flash-Lite, Sprint 2 prompt"] if n in scores]:
        s = scores[name]
        df = pd.DataFrame({"family": [family[j] for j in common], "p": s[:, 0], "r": s[:, 1]})
        for fam, d in df.groupby("family"):
            fam_rows.append({"method": name, "job_family": fam, "postings": len(d),
                             "precision": round(d["p"].mean(), 3), "recall": round(d["r"].mean(), 3),
                             "f1": round(f1(d["p"].mean(), d["r"].mean()), 3)})

    out = ROOT / "outputs/eval"
    out.mkdir(parents=True, exist_ok=True)
    suf = "_semantic" if a.semantic else ""
    summary.drop(columns=["simplicity"]).to_csv(out / f"extractor_comparison{suf}.csv", index=False)
    pd.DataFrame([{"method": n, "job_id": j, "precision": round(scores[n][i, 0], 3), "recall": round(scores[n][i, 1], 3)}
                  for n in scores for i, j in enumerate(common)]).to_csv(out / f"extractor_comparison_per_posting{suf}.csv",
                                                                         index=False)
    pd.DataFrame(fam_rows).to_csv(out / f"extractor_comparison_by_family{suf}.csv", index=False)
    (out / f"extractor_decision{suf}.txt").write_text("\n".join(lines) + "\n")

    with pd.option_context("display.width", 200, "display.max_colwidth", 60):
        print(summary.drop(columns=["simplicity"]).to_string(index=False))
    print("\n" + "\n".join(lines))
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()

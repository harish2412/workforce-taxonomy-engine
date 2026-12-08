"""End-to-end evaluation on the gold set: initiative text in, ranked tasks and skills out.

Unlike the Sprint 5 numbers (which started from the matched task), this starts from the raw
initiative sentence, so it measures the whole pipeline the demo runs.

  python src/evaluate_gold.py                 # config defaults (llm.enabled, scoring.alpha, dedupe on)
  python src/evaluate_gold.py --no-llm        # force LLM decomposition off
  python src/evaluate_gold.py --compare       # default vs dedupe off vs LLM flipped, plus alpha sweep

Writes outputs/eval/gold_eval_summary.csv and gold_eval_per_initiative.csv.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import ROOT, InitiativeEngine, load_config  # noqa: E402


def _canon(s: str) -> str:
    """Case- and dash-insensitive name key (Section A names use non-breaking hyphens, e.g. 'non\u2011citizens')."""
    for ch in "\u2010\u2011\u2012\u2013\u2014\u00a0":
        s = s.replace(ch, "-" if ch != "\u00a0" else " ")
    return " ".join(s.lower().split())


def _split(x) -> set[str]:
    if str(x) == "nan":
        return set()
    return {_canon(s) for s in str(x).split(";") if s.strip()}


def _pr(pred: list[str], gold: set[str], k: int):
    top = [_canon(p) for p in pred[:k]]
    hits = len(set(top) & gold)
    return hits / max(len(top), 1), hits / max(len(gold), 1), float(hits > 0)


def evaluate(eng: InitiativeEngine, gold: pd.DataFrame, use_llm: bool, alpha: float, ks=(1, 3, 5),
             dedupe: bool = True, cooc_weight: float | None = None):
    per = []
    for _, g in gold.iterrows():
        res = eng.run(g["initiative_name"], use_llm=use_llm, alpha=alpha, dedupe=dedupe, cooc_weight=cooc_weight,
                      top_tasks=max(ks), top_skills=max(ks), allow_model=None)
        gt, gs = _split(g["expected_tasks"]), _split(g["expected_skills"])
        row = {"initiative_id": g["initiative_id"], "initiative": g["initiative_name"],
               "top_tasks": " | ".join(res["tasks"]["task"].head(3)),
               "top_skills": " | ".join(res["skills"]["skill"].head(3)),
               "phrases": len(res["phrases"]), "top_task_score": round(res["top_task_score"], 3),
               "weak_match": res["weak_match"]}
        for k in ks:
            row[f"task_P@{k}"], row[f"task_R@{k}"], row[f"task_hit@{k}"] = _pr(res["tasks"]["task"].tolist(), gt, k)
            row[f"skill_P@{k}"], row[f"skill_R@{k}"], row[f"skill_hit@{k}"] = _pr(res["skills"]["skill"].tolist(), gs, k)
        per.append(row)
    per = pd.DataFrame(per)
    metric_cols = [c for c in per.columns if "@" in c]
    summary = per[metric_cols].mean().round(3)
    return per, summary


def check_names(eng, gold):
    """Gold-set names must match taxonomy names exactly, or every miss is a false negative."""
    task_names = {_canon(t) for t in eng.tasks["task"]}
    skill_names = {_canon(t) for t in eng.skills["skill"]}
    bad_t = sorted({t for x in gold["expected_tasks"] for t in _split(x)} - task_names)
    bad_s = sorted({s for x in gold["expected_skills"] for s in _split(x)} - skill_names)
    if bad_t or bad_s:
        print("WARNING: gold-set names not found in the loaded taxonomies (fix before trusting scores)")
        for t in bad_t:
            print("  task :", t)
        for s in bad_s:
            print("  skill:", s)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--cooc", action="store_true", help="also sweep the co-occurrence weight")
    ap.add_argument("--alpha", type=float, default=None)
    a = ap.parse_args()

    cfg = load_config()
    eng = InitiativeEngine(cfg)
    gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
    check_names(eng, gold)
    out = ROOT / "outputs/eval"
    out.mkdir(parents=True, exist_ok=True)

    base_alpha = cfg["scoring"]["alpha"] if a.alpha is None else a.alpha
    default_llm = bool(cfg["llm"].get("enabled", False)) and not a.no_llm
    base_cooc = float(cfg["scoring"].get("cooc_weight", 0.0) or 0.0)
    if a.compare:  # (llm, alpha, dedupe, cooc_weight)
        runs = ([(default_llm, base_alpha, True, base_cooc), (default_llm, base_alpha, False, base_cooc),
                 (not default_llm, base_alpha, True, base_cooc)]
                + [(default_llm, x, True, base_cooc) for x in (0.0, 0.25, 0.75, 1.0) if x != base_alpha])
    else:
        runs = [(default_llm, base_alpha, True, base_cooc)]
    if a.cooc:
        if eng.cooc is None:
            print("No co-occurrence matrix found: run `python src/cooccurrence.py --build` first.")
        else:
            runs += [(default_llm, x, True, w) for x in (0.25, 0.5) for w in (0.3, 0.5)]
            runs += [(default_llm, base_alpha, True, w) for w in (0.0, 0.15, 0.3, 0.5) if w != base_cooc]
            runs = list(dict.fromkeys(runs))

    rows, per_main = [], None
    for use_llm, alpha, dedupe, cw in runs:
        per, summary = evaluate(eng, gold, use_llm, alpha, dedupe=dedupe, cooc_weight=cw)
        rows.append({"llm_decomposition": use_llm, "alpha": alpha, "dedupe": dedupe, "cooc_weight": cw,
                     **summary.to_dict()})
        if per_main is None:
            per_main = per
        print(f"\nLLM={use_llm} alpha={alpha} dedupe={dedupe} cooc_weight={cw}\n{summary.to_string()}")
    print(f"\nWeak-match threshold: {eng.weak_task_score:.3f} ({eng.weak_source}); "
          f"gold initiatives flagged weak: {int(per_main['weak_match'].sum())} of {len(per_main)}")

    pd.DataFrame(rows).to_csv(out / "gold_eval_summary.csv", index=False)
    per_main.to_csv(out / "gold_eval_per_initiative.csv", index=False)
    print(f"\nSaved -> {out}")

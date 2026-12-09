"""LLM token counts for the sprint reports (the syllabus asks for token counts per sprint).

Reads outputs/logs/token_usage.csv and every other outputs/logs/token_usage_*.csv (one row per API call that
src/llm.py actually sent, one log per machine: the Mac log and token_usage_explorer.csv from Explorer; cached answers
cost nothing and are not logged). A machine's log can start as a copy of another, so rows that appear in two logs
(same timestamp, tag, model and token counts) are counted once. and groups the calls by project stage, provider and model. Also counts the cached
answers in outputs/llm_cache by step, which shows how many calls a re-run would have needed.

    python src/token_report.py
Writes outputs/eval/token_usage_summary.csv and token_usage_summary.md (a table to paste into a report).
"""
from __future__ import annotations

import glob
import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "outputs/logs/token_usage.csv"
LOGS = [LOG] + sorted((ROOT / "outputs/logs").glob("token_usage_*.csv"))  # the Mac log first, then other machines
KEY = ["timestamp", "tag", "model", "prompt_tokens", "completion_tokens"]
CACHE = ROOT / "outputs/llm_cache"
OUT_CSV = ROOT / "outputs/eval/token_usage_summary.csv"
OUT_MD = ROOT / "outputs/eval/token_usage_summary.md"

STAGES = [  # tag prefix -> stage of the project
    ("extraction_gemini_sprint2", "Sprint 2: LLM skill extraction (Sprint 2 prompt)"),
    ("extraction_gemini", "Skill extraction bake-off and v3 run (Gemini)"),
    ("sprint6_hierarchy", "Sprint 6: hierarchy review and rebuild"),
    ("sprint6_decompose", "Sprint 6: initiative decomposition (demo and gold set)"),
    ("task_extraction", "Final: same-corpus task extraction"),
    ("task_verification", "Final: task extraction verification"),
    ("task_topic_naming", "Final: task topic naming"),
    ("task_hierarchy", "Final: task hierarchy"),
    ("skill_topic_naming", "Final: skill topic naming"),
    ("skill_hierarchy", "Final: skill hierarchy"),
    ("hierarchy_review", "Final: hierarchy review (second model)"),
]


def read_logs() -> pd.DataFrame | None:
    """All token logs, with rows shared by two logs counted once."""
    parts = [pd.read_csv(p).assign(log=p.name) for p in LOGS if p.exists()]
    if not parts:
        return None
    log = pd.concat(parts, ignore_index=True)
    before = len(log)
    log = log.drop_duplicates(KEY)
    print(f"Token logs: {', '.join(p.name for p in LOGS if p.exists())}; {before - len(log):,} duplicate rows dropped")
    return log


def stage(tag: str) -> str:
    return next((name for prefix, name in STAGES if str(tag).startswith(prefix)), f"other ({tag})")


def main():
    rows = []
    log = read_logs()
    if log is not None:
        log["stage"] = log["tag"].map(stage)
        g = (log.groupby(["stage", "provider", "model"])
             .agg(calls=("tag", "size"), prompt_tokens=("prompt_tokens", "sum"),
                  completion_tokens=("completion_tokens", "sum"),
                  first=("timestamp", "min"), last=("timestamp", "max")).reset_index())
        g["total_tokens"] = g["prompt_tokens"] + g["completion_tokens"]
        rows = g
    cached = Counter()
    for f in glob.glob(str(CACHE / "*.json")):
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            continue
        cached[(stage(d.get("tag", "")), d.get("provider", ""), d.get("model", ""))] += 1
    cache = pd.DataFrame([{"stage": s, "provider": p, "model": m, "cached_answers": n}
                          for (s, p, m), n in cached.items()])
    df = rows.merge(cache, on=["stage", "provider", "model"], how="outer") if len(rows) else cache
    if df.empty:
        print("No token log and no cache found.")
        return
    for c in ["calls", "prompt_tokens", "completion_tokens", "total_tokens", "cached_answers"]:
        df[c] = df.get(c, 0)
        df[c] = df[c].fillna(0).astype(int)
    df = df.sort_values(["first", "stage"], na_position="last") if "first" in df else df.sort_values("stage")
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)

    cols = ["stage", "provider", "model", "calls", "prompt_tokens", "completion_tokens", "total_tokens",
            "cached_answers"]
    md = ["| Stage | Provider | Model | Calls | Prompt tokens | Completion tokens | Total | Cached answers |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in df[cols].itertuples(index=False):
        md.append(f"| {r.stage} | {r.provider} | {r.model} | {r.calls:,} | {r.prompt_tokens:,} | "
                  f"{r.completion_tokens:,} | {r.total_tokens:,} | {r.cached_answers:,} |")
    tot = df[["calls", "prompt_tokens", "completion_tokens", "total_tokens", "cached_answers"]].sum()
    md.append(f"| **Total** | | | {tot.calls:,} | {tot.prompt_tokens:,} | {tot.completion_tokens:,} | "
              f"{tot.total_tokens:,} | {tot.cached_answers:,} |")
    note = ("Calls and tokens: API calls actually sent, from outputs/logs/token_usage*.csv (all machines, duplicates "
            "counted once). Cached answers: responses "
            "stored in outputs/llm_cache, reused on re-runs at no cost. Steps that called an API outside src/llm.py "
            "(for example the original topic naming in src/name_clusters.py) are not in this log.")
    OUT_MD.write_text("\n".join(md) + "\n\n" + note + "\n")
    print("\n".join(md) + "\n\n" + note)
    print(f"\nSaved {OUT_CSV} and {OUT_MD}")


if __name__ == "__main__":
    main()

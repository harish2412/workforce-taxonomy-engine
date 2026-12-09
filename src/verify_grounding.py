"""Grounding check: is every piece of evidence the system shows really in a posting?

The same idea as Section A Team 1's Engine.verify, applied to our evidence.
  tasks   every same-corpus task statement carries a verbatim quote and its character span; the span must
          reproduce the quote in the raw posting ("exact"), or the quote must at least be found in that
          posting after normalising case and whitespace ("normalized"); otherwise "missing"
  skills  every skill statement in the taxonomy is traced back to the postings it was extracted from
          (data/extracted/skill_statements_sample.csv); it is grounded if it appears in at least one of them
  demo    the evidence the engine actually shows for the 30 gold initiatives (top tasks and skills, 3 quotes
          each) is checked the same way; needs their cached query embeddings, no GPU

    python src/verify_grounding.py            # corpus-level check + demo check
Writes outputs/eval/grounding_tasks.csv, grounding_skills.csv (the engine reads both to label evidence and to
show where each skill came from), grounding_failures.csv and grounding_report.txt.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import InitiativeEngine, MissingEmbedding, load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
POSTINGS = ROOT / "data/raw/sample_postings.csv"
SKILL_SOURCES = ROOT / "data/extracted/skill_statements_sample.csv"
OUT = ROOT / "outputs/eval"
TASKS_OUT, SKILLS_OUT = OUT / "grounding_tasks.csv", OUT / "grounding_skills.csv"
FAIL_OUT, REPORT = OUT / "grounding_failures.csv", OUT / "grounding_report.txt"


def norm(s) -> str:
    return " ".join(re.sub(r"[‘’]", "'", re.sub(r"[“”]", '"', str(s))).lower().split())


def check_tasks(cfg, desc: dict) -> pd.DataFrame:
    stm = pd.read_csv(ROOT / cfg["tasks"]["statements_csv"], dtype={"posting_id": str})
    if not {"evidence", "evidence_span"} <= set(stm.columns):
        return pd.DataFrame()
    rows = []
    for r in stm.itertuples():
        text = desc.get(str(r.posting_id))
        if text is None:
            status = "posting not found"
        else:
            a, b = (int(x) for x in str(r.evidence_span).split(":"))
            if text[a:b] == r.evidence:
                status = "exact"
            elif norm(r.evidence) in norm(text):
                status = "normalized"
            else:
                status = "missing"
        rows.append({"statement_id": r.statement_id, "posting_id": r.posting_id, "task_id": r.task_id,
                     "text": r.text, "evidence": r.evidence, "status": status})
    return pd.DataFrame(rows)


def check_skills_linked(cfg, desc: dict) -> pd.DataFrame:
    """Gemini statement table: every mention carries its posting and quote; the quote must be in that posting."""
    uniq = pd.read_csv(ROOT / cfg["skills"]["statements_csv"])
    links = pd.read_csv(ROOT / cfg["skills"]["postings_csv"], dtype={"job_id": str})
    links["found"] = [norm(q) in norm(desc.get(j, "")) for q, j in zip(links["quote"].fillna(""), links["job_id"])]
    rows = []
    by = {k: g for k, g in links.groupby("statement_id")}
    for u in uniq.itertuples():
        g = by.get(u.statement_id)
        if g is None:
            rows.append({"statement": u.statement, "n_postings": 0, "n_grounded": 0, "grounded": False})
            continue
        ok = g[g["found"]]
        ex = (ok if len(ok) else g).iloc[0]
        rows.append({"statement": u.statement, "n_postings": int(g["job_id"].nunique()),
                     "n_grounded": int(ok["job_id"].nunique()), "grounded": bool(len(ok)), "job_id": ex["job_id"],
                     "posting_title": ex["title"], "agency": ex["company_name"], "sentence": ex["sentence"],
                     "quote": ex["quote"]})
    return pd.DataFrame(rows)


def check_skills(cfg, desc: dict) -> pd.DataFrame:
    if cfg["skills"].get("postings_csv") and (ROOT / cfg["skills"]["postings_csv"]).exists():
        return check_skills_linked(cfg, desc)
    uniq = pd.read_csv(ROOT / cfg["skills"]["statements_csv"])
    col = next(c for c in ["statement", "text", "skill", "skill_statement", "clean_statement"] if c in uniq.columns)
    src = pd.read_csv(SKILL_SOURCES, dtype={"job_id": str})
    src["key"] = src["statement_norm"].fillna(src["statement"]).map(norm)
    src["found"] = [norm(s) in norm(desc.get(j, "")) or norm(n) in norm(desc.get(j, ""))
                    for s, n, j in zip(src["statement"], src["statement_norm"].fillna(""), src["job_id"])]
    by_key = {k: g for k, g in src.groupby("key")}
    rows = []
    for s in uniq[col].astype(str):
        g = by_key.get(norm(s))
        if g is None:
            rows.append({"statement": s, "n_postings": 0, "n_grounded": 0, "grounded": False})
            continue
        ok = g[g["found"]]
        ex = (ok if len(ok) else g).iloc[0]
        rows.append({"statement": s, "n_postings": int(g["job_id"].nunique()), "n_grounded": int(ok["job_id"].nunique()),
                     "grounded": bool(len(ok)), "job_id": ex["job_id"], "posting_title": ex["title"],
                     "agency": ex["company_name"], "sentence": ex["sentence"]})
    return pd.DataFrame(rows)


def check_demo(cfg, tasks_g: pd.DataFrame, skills_g: pd.DataFrame):
    gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
    eng = InitiativeEngine(cfg)
    t_ok = dict(zip(tasks_g["statement_id"], tasks_g["status"].isin(["exact", "normalized"]))) if len(tasks_g) else {}
    s_ok = dict(zip(skills_g["statement"].map(norm), skills_g["grounded"]))
    shown, failures, skipped = [], [], 0
    for g in gold.itertuples():
        try:
            res = eng.run(g.initiative_name, use_llm=False, allow_model=False)
        except MissingEmbedding:
            skipped += 1
            continue
        for kind, table in (("task", res["tasks"]), ("skill", res["skills"])):
            for _, row in table.iterrows():
                for e in row["evidence"]:
                    if kind == "task":
                        ok = t_ok.get(e.get("statement_id"), True) if t_ok else True
                    else:
                        ok = s_ok.get(norm(e.get("text", "")), False)
                    shown.append(ok)
                    if not ok:
                        failures.append({"initiative_id": g.initiative_id, "kind": kind,
                                         "item": row.get("task", row.get("skill")), "text": e.get("text"),
                                         "posting_id": e.get("posting_id", e.get("job_id", ""))})
    return shown, failures, skipped


def main():
    cfg = load_config()
    p = pd.read_csv(POSTINGS, usecols=["job_id", "description"], dtype={"job_id": str})
    desc = dict(zip(p["job_id"], p["description"].fillna("")))
    OUT.mkdir(parents=True, exist_ok=True)

    tg = check_tasks(cfg, desc)
    sg = check_skills(cfg, desc)
    if len(tg):
        tg.to_csv(TASKS_OUT, index=False)
    sg.to_csv(SKILLS_OUT, index=False)
    shown, failures, skipped = check_demo(cfg, tg, sg)

    fails = []
    if len(tg):
        fails.append(tg[~tg["status"].isin(["exact", "normalized"])].assign(kind="task statement"))
    fails.append(sg[~sg["grounded"]].assign(kind="skill statement"))
    fails.append(pd.DataFrame(failures).assign(kind="shown in demo") if failures else pd.DataFrame())
    pd.concat(fails, ignore_index=True).to_csv(FAIL_OUT, index=False)

    lines = ["Grounding check: is every piece of evidence really in a posting?", ""]
    if len(tg):
        vc = tg["status"].value_counts()
        lines += [f"Task statements: {len(tg):,}",
                  f"  quote reproduced exactly at its span: {vc.get('exact', 0):,} ({vc.get('exact', 0) / len(tg):.1%})",
                  f"  quote found after normalising case/whitespace: {vc.get('normalized', 0):,}",
                  f"  not found: {vc.get('missing', 0) + vc.get('posting not found', 0):,}", ""]
    else:
        lines += ["Task statements: the configured task file has no evidence spans (Section A tasks): skipped", ""]
    lines += [f"Skill statements in the taxonomy: {len(sg):,}",
              f"  traced to at least one source posting: {(sg['n_postings'] > 0).sum():,}",
              f"  found verbatim in at least one source posting: {sg['grounded'].sum():,} ({sg['grounded'].mean():.1%})",
              f"  median source postings per statement: {sg['n_postings'].median():.0f}", ""]
    if shown:
        lines += [f"Evidence shown for the gold initiatives: {len(shown):,} quotes, "
                  f"{np.mean(shown):.1%} grounded" + (f" ({skipped} initiatives skipped: no cached embedding)" if skipped else "")]
    else:
        lines += ["Evidence shown for the gold initiatives: not checked (no cached query embeddings)"]
    lines += ["", f"Failures listed in {FAIL_OUT.relative_to(ROOT)}"]
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

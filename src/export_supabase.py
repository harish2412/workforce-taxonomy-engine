"""Precompute everything the React demo shows and load it into Supabase (no GPU at demo time).

    python src/export_supabase.py --dump      # build outputs/supabase/*.json from the current config (no network)
    python src/export_supabase.py --load      # upload those files; needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY
                                              # in the environment (Explorer shell only; never in a file or the repo)
--dump runs the engine on every ready-to-run initiative (config demo_initiatives, the gold set and the test query
set) using cached embeddings, so it needs no GPU once those are cached. --load replaces the rows of each table.
The tables are created by supabase/schema.sql; the frontend reads them with the anon key (docs/SUPABASE.md).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_test_queries import status as query_status  # noqa: E402
from initiative_engine import InitiativeEngine, MissingEmbedding, load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/supabase"
TABLES = ["meta", "skill_topics", "task_topics", "task_skill_mapping", "examples", "metrics"]
KEYS = {"meta": "key", "skill_topics": "id", "task_topics": "id", "task_skill_mapping": "task_id",
        "examples": "id", "metrics": "key"}


def clean(v):
    """JSON-safe values: numpy scalars to Python, NaN to None."""
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def initiatives(cfg) -> pd.DataFrame:
    rows = [{"id": f"D{i:02d}", "initiative": t, "source": "demo"} for i, t in enumerate(cfg.get("demo_initiatives", []), 1)]
    gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
    rows += [{"id": f"G{int(r.initiative_id):02d}", "initiative": r.initiative_name, "source": "gold set"}
             for r in gold.itertuples()]
    tq = ROOT / "data/eval/test_queries.csv"
    if tq.exists():
        rows += [{"id": r.query_id, "initiative": r.initiative, "source": "test set"} for r in pd.read_csv(tq).itertuples()]
    return pd.DataFrame(rows).drop_duplicates("initiative")


def dump():
    cfg = load_config()
    eng = InitiativeEngine(cfg)
    sk, tk = eng.skills, eng.tasks
    req = set(getattr(eng, "excluded_skill_ids", set()))
    skill_rows = [{"id": int(r.topic_id), "name": r.skill, "description": r.description, "group_name": r.group,
                   "domain": r.domain, "status": r.status, "is_requirement": int(r.topic_id) in req,
                   "size": int(r.size), "esco_nearest": r.esco_nearest} for r in sk.itertuples()]
    tax = pd.read_csv(ROOT / cfg["tasks"]["taxonomy_csv"]).set_index("task_id")
    task_rows = []
    for r in tk.itertuples():
        t = tax.loc[r.task_id] if r.task_id in tax.index else {}
        task_rows.append({"id": str(r.task_id), "name": r.task, "description": t.get("description", ""),
                          "group_name": t.get("l2_name", ""), "domain": t.get("l3_name", ""),
                          "status": t.get("status", ""), "size": int(r.size),
                          "postings": t.get("postings"), "job_families": t.get("job_families", ""),
                          **{f"example_{i}": t.get(f"example_{i}", "") for i in (1, 2, 3)}})
    shared = {}
    mp = ROOT / "outputs/own_tasks/task_skill_mapping.csv"  # src/cooccurrence.py --direct
    if mp.exists():
        mm = pd.read_csv(mp, dtype={"task_topic_id": str})
        shared = {(a, int(b)): int(c) for a, b, c in zip(mm["task_topic_id"], mm["skill_topic_id"],
                                                          mm["shared_posting_count"])}
    mapping = []
    for i, t in enumerate(tk.itertuples()):
        for rank, j in enumerate(np.argsort(-eng.task_skill[i])[:10], 1):
            sid = int(sk["topic_id"].iloc[j])
            mapping.append({"task_id": str(t.task_id), "skill_id": sid, "semantic": float(eng.task_skill_sem[i, j]),
                            "cooccurrence": float(eng.cooc[i, j]) if eng.cooc is not None else None,
                            "shared_postings": shared.get((str(t.task_id), sid)),
                            "affinity": float(eng.task_skill[i, j]), "rank": rank})

    examples, skipped = [], []
    for q in initiatives(cfg).itertuples():
        try:
            try:
                res = eng.run(q.initiative, use_llm=True, allow_model=False)
            except MissingEmbedding:  # phrases not cached: initiative only
                res = eng.run(q.initiative, use_llm=False, allow_model=False)
        except MissingEmbedding:
            skipped.append(q.id)
            continue
        t, s = res["tasks"], res["skills"]
        examples.append({
            "id": q.id, "initiative": q.initiative, "source": q.source,
            "status": query_status(t["score"].head(5).to_numpy(), eng.weak_task_score),
            "weak_match": bool(res["weak_match"]), "top_task_score": float(res["top_task_score"]),
            "phrases": res["phrases"],
            "tasks": [{"id": str(r.task_id), "name": r.task, "score": float(r.score), "evidence": r.evidence}
                      for r in t.itertuples()],
            "skills": [{"id": int(r.topic_id), "name": r.skill, "score": float(r.score), "direct": float(r.direct),
                        "via_tasks": float(r.via_tasks), "linked_task": r.linked_task, "group": r.group,
                        "domain": r.domain, "evidence": r.evidence} for r in s.itertuples()],
            "seniority": res.get("seniority")})
    metrics = []
    gs = ROOT / "outputs/eval/gold_eval_summary.csv"
    if gs.exists():
        row = pd.read_csv(gs).iloc[0]
        for k in ["task_P@1", "task_R@3", "task_hit@3", "skill_P@1", "skill_R@5"]:
            if k in row:
                metrics.append({"key": k, "value": float(row[k]), "label": k.replace("_", " "), "section": "gold set"})
    meta = [{"key": "built_at", "value": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            {"key": "task_taxonomy", "value": cfg["tasks"]["taxonomy_csv"]},
            {"key": "skill_taxonomy", "value": cfg["skills"]["taxonomy_csv"]},
            {"key": "cooc_weight", "value": str(cfg["scoring"].get("cooc_weight", 0))},
            {"key": "weak_threshold", "value": f"{eng.weak_task_score:.4f}"}]
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in [("meta", meta), ("skill_topics", skill_rows), ("task_topics", task_rows),
                       ("task_skill_mapping", mapping), ("examples", examples), ("metrics", metrics)]:
        (OUT / f"{name}.json").write_text(json.dumps(clean(rows), ensure_ascii=False))
        print(f"  {name}: {len(rows):,} rows")
    if skipped:
        print(f"Skipped {len(skipped)} initiatives with no cached embedding: {' '.join(skipped)} "
              "(embed them on a GPU node with src/precompute.py --embed or evaluate_test_queries.py --embed)")
    print(f"Saved {OUT}")


def load():
    import requests

    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        sys.exit("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in this shell first (read -s, then export).")
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json",
         "Prefer": "resolution=merge-duplicates,return=minimal"}
    for name in ["task_skill_mapping", "examples", "metrics", "meta", "task_topics", "skill_topics"]:  # children first
        r = requests.delete(f"{url}/rest/v1/{name}?{KEYS[name]}=not.is.null", headers=h, timeout=60)
        if r.status_code >= 300:
            sys.exit(f"Clearing {name} failed ({r.status_code}): {r.text[:200]}")
    for name in TABLES:
        rows = json.loads((OUT / f"{name}.json").read_text())
        for i in range(0, len(rows), 500):
            r = requests.post(f"{url}/rest/v1/{name}", headers=h, data=json.dumps(rows[i:i + 500]), timeout=120)
            if r.status_code >= 300:
                sys.exit(f"Loading {name} failed ({r.status_code}): {r.text[:300]}")
        print(f"  {name}: {len(rows):,} rows loaded")
    print("Done. Check in the Supabase Table Editor, then share only the URL and the anon key with the frontend.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--load", action="store_true")
    a = ap.parse_args()
    if not (a.dump or a.load):
        ap.error("choose --dump and/or --load")
    if a.dump:
        dump()
    if a.load:
        load()

"""Optional live API for the React demo: answers any typed initiative using the GPU (Qwen3-Embedding-8B).

Without it the frontend still works from Supabase (precomputed examples only). With it running, the frontend's
health check succeeds and it enables free-text input.

    # on an Explorer GPU node (conda activate wte; pip install fastapi uvicorn)
    uvicorn src.api:app --host 0.0.0.0 --port 8000
    # on the presenting laptop, in another terminal: forward the port through the login node
    ssh -N -L 8000:<gpu node, e.g. d4055>:8000 explorer-login
    # the frontend then calls http://localhost:8000/health and /plan
GET /health -> {"ok": true, "gpu": true, ...}; POST /plan {"initiative": "..."} -> the same shape as an `examples`
row in Supabase.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from evaluate_test_queries import status as query_status  # noqa: E402
from export_supabase import clean  # noqa: E402
from initiative_engine import InitiativeEngine  # noqa: E402

app = FastAPI(title="Workforce Taxonomy Engine")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])
ENGINE = InitiativeEngine()


class Plan(BaseModel):
    initiative: str
    use_llm: bool = True


@app.get("/health")
def health():
    return {"ok": True, "gpu": ENGINE.embedder.gpu_available(), "tasks": len(ENGINE.tasks),
            "skills": len(ENGINE.skills), "weak_threshold": ENGINE.weak_task_score}


@app.post("/plan")
def plan(p: Plan):
    text = p.initiative.strip()
    if not 3 <= len(text) <= 500:
        raise HTTPException(400, "initiative must be 3 to 500 characters")
    res = ENGINE.run(text, use_llm=p.use_llm, allow_model=True)
    t, s = res["tasks"], res["skills"]
    return clean({
        "id": None, "initiative": text, "source": "live",
        "status": query_status(t["score"].head(5).to_numpy(), ENGINE.weak_task_score),
        "weak_match": bool(res["weak_match"]), "top_task_score": float(res["top_task_score"]),
        "phrases": res["phrases"],
        "tasks": [{"id": str(r.task_id), "name": r.task, "score": float(r.score), "evidence": r.evidence}
                  for r in t.itertuples()],
        "skills": [{"id": int(r.topic_id), "name": r.skill, "score": float(r.score), "direct": float(r.direct),
                    "via_tasks": float(r.via_tasks), "linked_task": r.linked_task, "group": r.group,
                    "domain": r.domain, "evidence": r.evidence} for r in s.itertuples()],
        "seniority": res.get("seniority")})

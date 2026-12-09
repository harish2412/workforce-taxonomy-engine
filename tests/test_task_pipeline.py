"""Tests for the same-corpus task pipeline helpers. No API calls, no GPU, no data files needed.

    python tests/test_task_pipeline.py        # or: python -m pytest tests/
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cooccurrence as C  # noqa: E402
import evaluate_test_queries as Q  # noqa: E402
import task_extraction as TE  # noqa: E402
import verify_grounding as V  # noqa: E402

POST = SimpleNamespace(
    job_id="P1", title="Clinic Coordinator", company_name="Acme Health", job_family="Healthcare",
    description=("Responsibilities: Greet patients and answer phone inquiries. Reconcile daily payments.\n"
                 "Requirements: Bachelor’s degree. Able to lift 25 lbs. Other duties as assigned."))


def item(task, t="task", ev=None, section="responsibilities", conf="high"):
    return {"task": task, "type": t, "evidence": ev if ev is not None else task, "section": section,
            "confidence": conf}


def test_check_keeps_grounded_tasks_with_spans():
    kept, rej = TE.check(POST, [item("Greet arriving patients", ev="Greet patients and answer phone inquiries")], "m")
    assert len(kept) == 1 and not rej
    a, b = map(int, kept[0]["evidence_span"].split(":"))
    assert POST.description[a:b] == kept[0]["evidence"]
    assert kept[0]["confidence"] == "high"


def test_check_rejects_non_tasks_and_ungrounded():
    items = [item("Hold a bachelor's degree", t="requirement", ev="Bachelor’s degree"),
             item("Run payroll for the company", ev="Runs payroll for 500 staff"),
             item("Perform other duties as assigned", ev="Other duties as assigned"),
             item("Greet", ev="Greet patients"),
             item("Reconcile daily payments"), item("Reconcile daily payments.")]
    kept, rej = TE.check(POST, items, "m")
    reasons = sorted(r["reason"] for r in rej)
    assert [k["task_text"] for k in kept] == ["Reconcile daily payments"]
    assert reasons == sorted(["requirement (model)", "evidence not found in posting", "boilerplate",
                              "length (1 words)", "duplicate"])


def test_verify_attaches_verdicts_and_falls_back(monkeypatch=None):
    kept, _ = TE.check(POST, [item("Greet arriving patients", ev="Greet patients"),
                              item("Reconcile daily payments")], "m")

    class Prose:
        model = "prose-model"

        def complete_json(self, *a, **k):
            raise TE.LLMError("Unparseable JSON from prose-model: not valid JSON")

    class Good:
        model = "good-model"

        def complete_json(self, *a, **k):
            return {"verdicts": [{"n": 1, "verdict": "duty"}, {"n": 2, "verdict": "skill", "note": "x"}],
                    "missed": ["Able to lift 25 lbs", "not in the posting at all"]}

    missed = TE.verify(Prose(), POST, kept, fallback=Good())
    assert [r["verdict"] for r in kept] == ["duty", "skill"]
    assert {r["verifier"] for r in kept} == {"good-model"}
    assert [m["grounded"] for m in missed] == [True, False]


def test_status_rule_and_auc():
    assert Q.status([0.5, 0.4], 0.6) == "out_of_scope"
    assert Q.status([0.7, 0.5], 0.6) == "partial"
    assert Q.status([0.7, 0.65, 0.2], 0.6) == "supported"
    assert Q.auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert Q.auc([0.5], [0.5]) == 0.5


def test_norm_matches_quotes_and_spacing():
    assert V.norm("Bachelor’s  Degree\n") == "bachelor's degree"
    assert V.norm("“Hi”") == '"hi"'


def test_jaccard():
    import pandas as pd
    PT = pd.DataFrame({"t1": [1, 1, 0], "t2": [0, 1, 1]}, index=["a", "b", "c"])
    PS = pd.DataFrame({"s1": [1, 0, 0], "s2": [1, 1, 1]}, index=["a", "b", "c"])
    jac, inter, _, _ = C.jaccard(PT, PS)
    assert np.allclose(jac, [[0.5, 2 / 3], [0.0, 2 / 3]]) and inter.tolist() == [[1, 2], [0, 2]]


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
    print(f"{len(tests)} passed")

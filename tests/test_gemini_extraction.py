"""Tests for src/gemini_extraction.py and the JSON handling in src/llm.py. No API calls are made.

    python tests/test_gemini_extraction.py        # or: python -m pytest tests/
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import gemini_extraction as G  # noqa: E402
import llm as L  # noqa: E402

POST = SimpleNamespace(
    job_id="T1", title="Staff Accountant", company_name="Acme Corp",
    description=("About us: Acme Corp is growing.\n"
                 "Responsibilities: Prepare monthly reports in Excel. Reconcile accounts using QuickBooks.\n"
                 "Requirements: Bachelor\u2019s degree in Accounting. 3+ years of experience. "
                 "Strong knowledge of GAAP and  accounts   payable. Excellent written and verbal communication.\n"
                 "We offer 401k and paid time off. Acme Corp is an equal opportunity employer."))


def item(i, t="skill", ev=None, section="requirements", level="required", cat="knowledge"):
    return {"item": i, "type": t, "evidence": ev if ev is not None else i, "section": section, "level": level,
            "category": cat}


def test_rules():
    reject = {"prepare monthly reports": "task", "bachelor's degree": "requirement", "3+ years experience": "requirement",
              "willingness to travel": "requirement", "lift 50 lbs": "requirement", "401k": "other",
              "staff accountant": "job title", "a b c d e f g": "not atomic"}
    keep = ["master data management", "process improvement", "design thinking", "lead generation",
            "inventory management", "benefits administration", "payroll", "accounts payable", "travel booking"]
    for phrase, why in reject.items():
        r = G.rule_check(phrase, POST.title, POST.company_name)
        assert r and r.startswith(why), (phrase, r)
    for phrase in keep:
        assert G.rule_check(phrase, POST.title, POST.company_name) is None, phrase


def test_grounding_ignores_case_quotes_dashes_spacing():
    text = "We need strong knowledge of GAAP and  accounts   payable \u2013 plus Bachelor\u2019s degree."
    g, span, sent = G.ground("accounts payable", "Accounts Payable", text)
    assert g == "exact" and span == "accounts   payable", (g, span)
    g, span, _ = G.ground("x", "bachelor's degree", text)
    assert g == "exact" and span == "Bachelor\u2019s degree"
    g, _, _ = G.ground("gaap", "deep expertise in GAAP reporting", text)  # paraphrased quote, item present
    assert g == "item_only"
    g, _, _ = G.ground("quantum computing", "quantum computing", text)
    assert g == "no"
    assert sent.startswith("We need strong knowledge")


def test_process_keeps_only_grounded_skills():
    items = [
        item("Microsoft Excel", ev="Prepare monthly reports in Excel", section="responsibilities", level="unspecified",
             cat="tool"),
        item("prepare monthly reports", t="task", section="responsibilities"),
        item("QuickBooks", ev="using QuickBooks", section="responsibilities", cat="tool"),
        item("gaap", ev="Strong knowledge of GAAP"),
        item("accounts payable"),
        item("written communication", ev="Excellent written and verbal communication", cat="competency"),
        item("verbal communication", ev="Excellent written and verbal communication", cat="competency"),
        item("bachelor's degree in accounting", t="requirement", ev="Bachelor's degree in Accounting"),
        item("3+ years of experience", ev="3+ years of experience"),            # model said skill; rule catches it
        item("401k", t="other", ev="We offer 401k"),
        item("SAP", ev="Experience with SAP"),                                  # invented: not in the posting
        item("GAAP", ev="knowledge of GAAP"),                                   # duplicate of gaap
        item("manage vendor relationships", ev="Reconcile accounts"),           # duty phrasing
        "not a dict",
    ]
    kept, rej = G.process(items, POST, "test-model")
    names = [k["statement"] for k in kept]
    assert names == ["Microsoft Excel", "QuickBooks", "GAAP", "accounts payable", "written communication",
                     "verbal communication"], names
    reasons = {r["item"]: r["reason"] for r in rej}
    assert reasons["prepare monthly reports"] == "task (model)"
    assert reasons["bachelor's degree in accounting"] == "requirement (model)"
    assert reasons["3+ years of experience"].startswith("requirement")
    assert reasons["401k"] == "other (model)"
    assert reasons["SAP"] == "evidence not found in posting"
    assert reasons["GAAP"] == "duplicate"
    assert reasons["manage vendor relationships"].startswith("task phrasing")
    excel = kept[0]
    assert excel["raw_span"] == "Prepare monthly reports in Excel" and excel["grounded"] == "exact"
    assert excel["confidence"] == "medium"          # responsibilities section, level unspecified
    assert kept[2]["confidence"] == "high"          # requirements section
    assert all(k["kind"] == "skill" and k["method"] == "llm" for k in kept)
    assert [k["statement_id"] for k in kept][:2] == ["GEM_T1_001", "GEM_T1_002"]
    assert set(kept[0]) >= set(G.COLUMNS)


def test_certifications_by_variant():
    assert G.rule_check("cpr certification", POST.title, POST.company_name).startswith("requirement")
    assert G.rule_check("cpr certification", POST.title, POST.company_name, keep_certifications=True) is None
    assert G.rule_check("driver's license", POST.title, POST.company_name, keep_certifications=True).startswith("requirement")
    kept, rej = G.process([item("CPR", ev="current CPR certification", cat="certification")],
                          SimpleNamespace(**{**POST.__dict__, "description": POST.description + " Current CPR certification."}),
                          "m", "v3")
    assert [k["statement"] for k in kept] == ["CPR"] and kept[0]["variant"] == "v3"


def test_sprint2_variant_is_faithful():
    prompt = G.build_prompt("T", "Some description", "sprint2")
    assert prompt.endswith("\nSome description") and "{" not in prompt.split("Job description:")[-1]
    kept, rej = G.process([{"item": "Customer service", "type": "skill", "evidence": "Customer service"},
                           {"item": "Bachelor's degree", "type": "skill", "evidence": "Bachelor's degree"}],
                          POST, "m", "sprint2")
    assert [k["statement"] for k in kept] == ["Customer service", "Bachelor's degree"] and not rej


def test_brand_case():
    assert G.brand_case("drchrono", "Accuracy in DrChrono Appointments") == "DrChrono"
    assert G.brand_case("sql", "Strong SQL skills") == "SQL"
    assert G.brand_case("quickbooks", "using QuickBooks Online") == "QuickBooks"
    assert G.brand_case("customer service", "Customer Service skills") == "customer service"
    assert G.brand_case("conflict resolution", "CONFLICT RESOLUTION AND MORE") == "conflict resolution"
    assert G.brand_case("excel", "no match here") == "excel"


def test_parse_json_salvage_and_errors():
    assert L.parse_json('```json\n{"items": []}\n```') == {"items": []}
    cut = '{"items": [{"item": "a"}, {"item": "b"}, {"item": "c'
    assert L.parse_json(cut) == {"items": [{"item": "a"}, {"item": "b"}]}
    try:
        L.parse_json("no json here")
        raise AssertionError("should fail")
    except ValueError:
        pass


def test_bad_json_is_not_cached():
    with tempfile.TemporaryDirectory() as d:
        client = L.LLM({"provider": "gemini", "model": "m", "cache_dir": d, "token_log": f"{d}/t.csv"})
        client._gemini = lambda *a, **k: ("garbage", 1, 1)
        try:
            client.complete_json("p", schema={"type": "OBJECT"})
            raise AssertionError("should fail")
        except L.LLMError:
            pass
        assert not list(Path(d).glob("*.json")), "an unparseable response must not stay in the cache"
        client._gemini = lambda *a, **k: ('{"items": []}', 1, 1)
        assert client.complete_json("p", schema={"type": "OBJECT"}) == {"items": []}
        assert len(list(Path(d).glob("*.json"))) == 1
        assert client.complete_json("p", schema={"type": "OBJECT"}) == {"items": []} and client.cache_hits == 1


def test_cache_key_unchanged_without_schema():
    with tempfile.TemporaryDirectory() as d:
        c = L.LLM({"provider": "anthropic", "model": "m", "cache_dir": d, "token_log": f"{d}/t.csv"})
        import hashlib
        old = hashlib.sha256(json.dumps(["anthropic", "m", "", "p", True]).encode()).hexdigest()
        assert c._cache_path("p", "", True, None).name == f"{old}.json"


def test_retry_on_unparseable_then_success():
    calls = []

    class Fake:
        model = "m"

        def complete_json(self, prompt, tag="", schema=None, system=""):
            calls.append(system)
            if not system:
                raise L.LLMError("Unparseable JSON from m: x")
            return {"items": [item("gaap", ev="knowledge of GAAP")]}

    kept, rej = G.extract_one(Fake(), POST)
    assert len(calls) == 2 and [k["statement"] for k in kept] == ["GAAP"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"ok  {t.__name__}")
    print(f"\nAll {len(tests)} tests passed.")

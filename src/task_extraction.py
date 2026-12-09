"""Phase 1 of the same-corpus task taxonomy: extract task statements from our own 400 sample postings.

The same 400 postings (same job_id values) that the skill taxonomy comes from, so tasks and skills share
posting IDs and co-occurrence is defined.

Steps for every posting:
  1. extraction: an LLM lists duty-like items with a verbatim evidence quote (prompts/task_extraction.txt)
  2. deterministic checks: the quote must be found in the posting (its character offsets become
     evidence_span), the model's type must be "task", 3 to 25 words, no boilerplate, no duplicates
  3. verification: a second, independent prompt on a different model judges every kept task
     (duty / skill / requirement / unsupported / other) and lists duties the extraction missed
     (prompts/task_verification.txt); missed quotes are searched for in the posting as well
Automated precision = share of kept tasks judged "duty"; automated recall = duties found /
(duties found + grounded missed duties). Only tasks judged "duty" go on to clustering.

    python src/task_extraction.py --limit 3 --show          # quick test on 3 postings
    python src/task_extraction.py                           # all 400 (cached and resumable; parallel calls)
    python src/task_extraction.py --dry-run                 # print the first prompt, no calls
Models: --model (extraction, default claude-opus-5-5) and --verifier (default claude-sonnet-5-5); both
read ANTHROPIC_API_KEY from .env. --provider/--verifier-provider switch to another backend in llm.py.

Writes
  data/extracted/task_statements_own.csv           every kept task with its verdict (clustering uses verdict == duty)
  data/extracted/task_statements_own_rejected.csv  items removed by the checks, with the reason
  data/extracted/task_missed_own.csv               duties the verifier says were missed (grounded or not)
  outputs/eval/task_extraction_quality.txt         precision / recall summary
  outputs/eval/task_extraction_per_posting.csv
  outputs/review/task_extraction_spotcheck_10.csv  10 postings for the 15-minute human check (fill human_ok)
"""
from __future__ import annotations

import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemini_extraction import OTHER_RE, find_span, load_postings, norm, sentence_around  # noqa: E402
from initiative_engine import load_config  # noqa: E402
from llm import LLM, LLMError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXTRACT_PROMPT = ROOT / "prompts/task_extraction.txt"
VERIFY_PROMPT = ROOT / "prompts/task_verification.txt"
OUT = ROOT / "data/extracted/task_statements_own.csv"
REJECTED = OUT.with_name("task_statements_own_rejected.csv")
MISSED = ROOT / "data/extracted/task_missed_own.csv"
QUALITY = ROOT / "outputs/eval/task_extraction_quality.txt"
PER_POSTING = ROOT / "outputs/eval/task_extraction_per_posting.csv"
SPOTCHECK = ROOT / "outputs/review/task_extraction_spotcheck_10.csv"

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_VERIFIER = "claude-sonnet-5-5"
MAX_CHARS = 30000
MIN_WORDS, MAX_WORDS = 3, 25
TYPES = ["task", "skill", "requirement", "other"]
SECTIONS = ["responsibilities", "requirements", "preferred", "about", "other"]
CONFIDENCES = ["high", "medium", "low"]
VERDICTS = ["duty", "skill", "requirement", "unsupported", "other"]
BOILERPLATE_RE = re.compile(r"\b(other (related )?duties|duties as (assigned|required)|as assigned by)\b", re.I)

COLUMNS = ["statement_id", "posting_id", "title", "company_name", "job_family", "task_text", "evidence",
           "evidence_span", "sentence", "section", "confidence", "model_confidence", "verdict",
           "verdict_note", "model", "verifier"]
REJECT_COLUMNS = ["posting_id", "title", "task_text", "model_type", "reason", "evidence", "section"]

EXTRACT_SCHEMA = {"type": "OBJECT", "properties": {"items": {"type": "ARRAY", "items": {
    "type": "OBJECT",
    "properties": {"task": {"type": "STRING"}, "type": {"type": "STRING", "enum": TYPES},
                   "evidence": {"type": "STRING"}, "section": {"type": "STRING", "enum": SECTIONS},
                   "confidence": {"type": "STRING", "enum": CONFIDENCES}},
    "required": ["task", "type", "evidence", "section", "confidence"]}}}, "required": ["items"]}
VERIFY_SCHEMA = {"type": "OBJECT", "properties": {
    "verdicts": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "n": {"type": "INTEGER"}, "verdict": {"type": "STRING", "enum": VERDICTS}, "note": {"type": "STRING"}},
        "required": ["n", "verdict"]}},
    "missed": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["verdicts", "missed"]}


def make_llm(cfg: dict, model: str, provider: str) -> LLM:
    return LLM({**cfg.get("llm", {}), "provider": provider, "model": model, "max_tokens": 16000,
                "temperature": 0})


def _clean(v, allowed, default):
    v = str(v or "").strip().lower()
    return v if v in allowed else default


def task_key(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9+#]+", norm(s)))


def extract_prompt(post) -> str:
    return EXTRACT_PROMPT.read_text(encoding="utf-8").format(title=post.title,
                                                              description=post.description[:MAX_CHARS])


def verify_prompt(post, kept: list) -> str:
    items = "\n".join(f'{i}. {r["task_text"]}  [quote: "{r["evidence"]}"]' for i, r in enumerate(kept, 1))
    return VERIFY_PROMPT.read_text(encoding="utf-8").format(title=post.title,
                                                             description=post.description[:MAX_CHARS], items=items)


def check(post, items: list, model: str):
    """Deterministic checks on the model's items. Returns (kept, rejected)."""
    text = str(post.description)
    kept, rejected, seen = [], [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        task = " ".join(str(it.get("task", "")).split()).strip(" .;:")
        mtype = _clean(it.get("type"), TYPES, "task")
        section = _clean(it.get("section"), SECTIONS, "other")
        mconf = _clean(it.get("confidence"), CONFIDENCES, "medium")
        evidence = str(it.get("evidence", ""))
        span = find_span(text, evidence)
        n_words = len(task.split())

        reason = None
        if mtype != "task":
            reason = f"{mtype} (model)"
        elif span is None:
            reason = "evidence not found in posting"
        elif not MIN_WORDS <= n_words <= MAX_WORDS:
            reason = f"length ({n_words} words)"
        elif BOILERPLATE_RE.search(task) or OTHER_RE.search(task):
            reason = "boilerplate"
        else:
            k = task_key(task)
            if k in seen:
                reason = "duplicate"
            seen.add(k)
        if reason:
            rejected.append({"posting_id": post.job_id, "title": post.title, "task_text": task, "model_type": mtype,
                             "reason": reason, "evidence": evidence, "section": section})
            continue
        conf = "low" if mconf == "low" else ("high" if mconf == "high" and section == "responsibilities"
                                             else "medium")
        kept.append({"posting_id": post.job_id, "title": post.title, "company_name": post.company_name,
                     "job_family": getattr(post, "job_family", ""), "task_text": task,
                     "evidence": text[span[0]:span[1]], "evidence_span": f"{span[0]}:{span[1]}",
                     "sentence": sentence_around(text, *span), "section": section, "confidence": conf,
                     "model_confidence": mconf, "model": model})
    return kept, rejected


JSON_ONLY = "Answer with the JSON object only: no explanation before or after it."


def verify(vllm: LLM, post, kept: list, fallback: LLM | None = None):
    """Attach verdicts to kept tasks; return the verifier's missed duties with their grounding.
    The verifier sometimes answers in prose: it is asked once more for JSON only, and if it still answers in
    prose the fallback model (the extractor's) verifies that posting; the verifier column records which one."""
    if not kept:
        return []
    prompt = verify_prompt(post, kept)
    used, out = vllm, None
    for model, tag, system in ((vllm, "task_verification", ""), (vllm, "task_verification_retry", JSON_ONLY),
                               (fallback, "task_verification_fallback", JSON_ONLY)):
        if model is None:
            continue
        try:
            out = model.complete_json(prompt, tag=tag, schema=VERIFY_SCHEMA, system=system)
            used = model
            break
        except LLMError as e:
            if "Unparseable" not in str(e):
                raise
    if out is None:
        raise LLMError(f"Unparseable JSON from every verifier for posting {post.job_id}")
    by_n = {}
    for v in (out.get("verdicts", []) if isinstance(out, dict) else []):
        try:
            by_n[int(v.get("n"))] = v
        except (TypeError, ValueError):
            continue
    for i, r in enumerate(kept, 1):
        v = by_n.get(i, {})
        r["verdict"] = _clean(v.get("verdict"), VERDICTS, "unchecked")
        r["verdict_note"] = str(v.get("note", "") or "") if r["verdict"] != "duty" else ""
        r["verifier"] = used.model
    missed = []
    for q in (out.get("missed", []) if isinstance(out, dict) else []):
        span = find_span(post.description, str(q))
        missed.append({"posting_id": post.job_id, "title": post.title, "quote": str(q),
                       "grounded": span is not None,
                       "evidence_span": f"{span[0]}:{span[1]}" if span else ""})
    return missed


def process_posting(llm: LLM, vllm: LLM | None, post):
    try:
        out = llm.complete_json(extract_prompt(post), tag="task_extraction", schema=EXTRACT_SCHEMA)
    except LLMError as e:
        if "Unparseable" not in str(e):
            raise
        out = llm.complete_json(extract_prompt(post), tag="task_extraction_retry", schema=EXTRACT_SCHEMA,
                                system="If the list is long, keep each task short so the JSON is complete.")
    items = out.get("items", []) if isinstance(out, dict) else out
    kept, rejected = check(post, items if isinstance(items, list) else [], llm.model)
    missed = verify(vllm, post, kept, fallback=llm) if vllm else []
    for i, r in enumerate(kept, 1):
        r["statement_id"] = f"TSK_{post.job_id}_{i:03d}"
        r.setdefault("verdict", "unchecked")
        r.setdefault("verdict_note", "")
        r.setdefault("verifier", "")
    return kept, rejected, missed


def quality(kept: pd.DataFrame, missed: pd.DataFrame, n_posts: int) -> tuple[str, pd.DataFrame]:
    duty = kept["verdict"].eq("duty")
    checked = kept["verdict"].ne("unchecked")
    gm = missed[missed["grounded"]] if len(missed) else missed
    precision = duty[checked].mean() if checked.any() else float("nan")
    found, miss = int(duty.sum()), len(gm)
    recall = found / (found + miss) if found + miss else float("nan")

    per = pd.DataFrame({"posting_id": kept["posting_id"].unique()})
    g = kept.groupby("posting_id")
    per["kept"] = per["posting_id"].map(g.size())
    per["duty"] = per["posting_id"].map(g["verdict"].apply(lambda s: (s == "duty").sum()))
    per["missed_grounded"] = per["posting_id"].map(gm.groupby("posting_id").size() if len(gm) else {}).fillna(0)
    per["precision"] = per["duty"] / per["kept"]
    per["recall"] = per["duty"] / (per["duty"] + per["missed_grounded"]).replace(0, np.nan)

    lines = [f"Task extraction quality (automated check), {n_posts} postings",
             f"  extractor: {kept['model'].iloc[0] if len(kept) else '-'}; verifier: "
             f"{kept['verifier'].replace('', np.nan).dropna().iloc[0] if kept['verifier'].astype(bool).any() else 'none'}",
             f"  kept after deterministic checks: {len(kept):,} tasks in {kept['posting_id'].nunique()} postings "
             f"({len(kept) / max(kept['posting_id'].nunique(), 1):.1f} per posting)",
             "  verdicts: " + ", ".join(f"{k} {v}" for k, v in kept["verdict"].value_counts().items()),
             f"  automated precision (share judged duty): {precision:.3f}",
             f"  automated recall (duty / (duty + grounded missed)): {recall:.3f}  [{found} found, {miss} missed]",
             f"  per-posting precision median {per['precision'].median():.3f}, recall median {per['recall'].median():.3f}",
             f"  missed duties whose quote was not found in the posting (ignored): "
             f"{int((~missed['grounded']).sum()) if len(missed) else 0}",
             "  confidence: " + ", ".join(f"{k} {v}" for k, v in kept["confidence"].value_counts().items()),
             "  Only verdict == duty goes to clustering. The 10-posting human spot-check "
             "(outputs/review/task_extraction_spotcheck_10.csv) is a sanity check on these numbers."]
    return "\n".join(lines), per


def spotcheck(kept: pd.DataFrame, missed: pd.DataFrame, n: int = 10, seed: int = 0) -> pd.DataFrame:
    ids = pd.Series(kept["posting_id"].unique()).sample(min(n, kept["posting_id"].nunique()), random_state=seed)
    a = kept[kept["posting_id"].isin(ids)][["posting_id", "title", "statement_id", "task_text", "evidence",
                                            "verdict", "verdict_note"]].assign(row="extracted")
    b = (missed[missed["posting_id"].isin(ids) & missed["grounded"]]
         .rename(columns={"quote": "evidence"})[["posting_id", "title", "evidence"]]
         .assign(row="missed by extraction", verdict="missed")) if len(missed) else pd.DataFrame()
    out = pd.concat([a, b], ignore_index=True).sort_values(["posting_id", "row"])
    out["human_ok"] = ""
    out["human_note"] = ""
    return out[["posting_id", "title", "row", "statement_id", "task_text", "evidence", "verdict",
                "verdict_note", "human_ok", "human_note"]]


def run(limit=None, job_ids=None, model=DEFAULT_MODEL, verifier=DEFAULT_VERIFIER, provider="anthropic",
        verifier_provider="anthropic", workers=6, show=False, dry_run=False, no_verify=False):
    cfg = load_config()
    posts = load_postings("sample")
    fam = pd.read_csv(ROOT / "data/raw/sample_postings.csv", usecols=["job_id", "job_family"])
    posts = posts.merge(fam.assign(job_id=fam["job_id"].astype(str)), on="job_id", how="left")
    posts["job_family"] = posts["job_family"].fillna("")
    if job_ids:
        posts = posts[posts["job_id"].isin([str(j) for j in job_ids])]
    if limit:
        posts = posts.head(limit)
    if dry_run:
        print(extract_prompt(posts.iloc[0]))
        return
    llm = make_llm(cfg, model, provider)
    vllm = None if no_verify else make_llm(cfg, verifier, verifier_provider)
    print(f"Extracting tasks with {provider}/{model}, verifying with "
          f"{'nothing' if vllm is None else verifier_provider + '/' + verifier}: {len(posts)} postings, {workers} at a time")

    results, failed = {}, []
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(process_posting, llm, vllm, p): p for p in posts.itertuples(index=False)}
            for n, fut in enumerate(as_completed(futures), 1):
                p = futures[fut]
                try:
                    kept, rej, miss = fut.result()
                except Exception as e:  # one failure never stops the run; finished postings are cached
                    failed.append(p.job_id)
                    print(f"[{n}/{len(posts)}] {p.job_id} FAILED: {str(e)[:150]}")
                    continue
                results[p.job_id] = (kept, rej, miss)
                duty = sum(r["verdict"] == "duty" for r in kept)
                print(f"[{n}/{len(posts)}] {p.job_id} {str(p.title)[:40]:40s} {len(kept):3d} tasks "
                      f"({duty} duty), {len(rej):3d} left out, {len(miss):2d} missed")
                if show:
                    for r in kept:
                        print(f"      + [{r['verdict']:11s}] {r['task_text']}")
                    for r in rej:
                        print(f"      - {r['task_text'][:60]:60s} {r['reason']}")
                    for m in miss:
                        print(f"      ? missed{'' if m['grounded'] else ' (quote not found)'}: {m['quote'][:70]}")
    except KeyboardInterrupt:
        print("\nInterrupted: saving what was done so far (re-run to continue; finished postings are cached).")

    order = [p for p in posts["job_id"] if p in results]
    kept = pd.DataFrame([r for j in order for r in results[j][0]], columns=COLUMNS)
    rej = pd.DataFrame([r for j in order for r in results[j][1]], columns=REJECT_COLUMNS)
    miss = pd.DataFrame([r for j in order for r in results[j][2]],
                        columns=["posting_id", "title", "quote", "grounded", "evidence_span"])
    partial = bool(limit or job_ids or failed or len(order) < len(posts))
    out = OUT.with_name(OUT.stem + "_partial.csv") if partial else OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    kept.to_csv(out, index=False)
    rej.to_csv(out.with_name(out.stem + "_rejected.csv"), index=False)
    miss.to_csv(MISSED.with_name(MISSED.stem + "_partial.csv") if partial else MISSED, index=False)
    print(f"\nKept {len(kept):,} tasks for {kept['posting_id'].nunique()} postings -> {out}")
    for reason, c in rej["reason"].value_counts().items():
        print(f"    {c:5d}  {reason}")

    if len(kept):
        report, per = quality(kept, miss, len(order))
        q_path = QUALITY.with_name(QUALITY.stem + "_partial.txt") if partial else QUALITY
        q_path.parent.mkdir(parents=True, exist_ok=True)
        q_path.write_text(report + "\n")
        per.to_csv(PER_POSTING.with_name(PER_POSTING.stem + "_partial.csv") if partial else PER_POSTING, index=False)
        if not partial:
            SPOTCHECK.parent.mkdir(parents=True, exist_ok=True)
            spotcheck(kept, miss).to_csv(SPOTCHECK, index=False)
        print("\n" + report)
    if failed:
        print(f"FAILED ({len(failed)}): {' '.join(failed)}  -> run the same command again to retry")
    print("Status: " + ("COMPLETE" if not partial else
                        f"INCOMPLETE or test run ({len(posts) - len(order)} postings not done)"))
    print(f"Cache hits: extraction {llm.cache_hits}" + (f", verification {vllm.cache_hits}" if vllm else "")
          + f". Token log: {llm.token_log}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--job-ids", nargs="*")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--provider", default="anthropic")
    ap.add_argument("--verifier", default=DEFAULT_VERIFIER)
    ap.add_argument("--verifier-provider", default="anthropic")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    run(a.limit, a.job_ids, a.model, a.verifier, a.provider, a.verifier_provider, a.workers, a.show,
        a.dry_run, a.no_verify)


if __name__ == "__main__":
    main()

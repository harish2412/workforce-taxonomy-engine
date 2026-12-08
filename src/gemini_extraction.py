"""Gemini skill extraction: SKILLS ONLY (Section B), the LLM counterpart of the Rule + NLP extractor.

Section B extracts capabilities (knowledge, techniques, tools, languages, competencies). Tasks belong to
Section A, and requirements such as degrees or years of experience are conditions, not skills. So the model
classifies every item it finds as skill / task / requirement / other, and only skills are kept.

Every kept skill must be traceable: the model quotes its evidence, and the quote is searched for in the
posting text. Items are then checked by deterministic rules, so nothing depends on the model alone:

  1. model type is task, requirement or other        -> rejected (reason recorded)
  2. evidence not found in the posting               -> rejected (possibly invented)
  3. more than 6 words, or empty                     -> rejected (not atomic)
  4. reads as a duty ("prepare reports")             -> rejected (task phrasing)
  5. degree, licence, years, shift, travel, lifting  -> rejected (requirement)
  6. pay, benefits, equal-opportunity text           -> rejected (other)
  7. same as the job title or the company            -> rejected
  8. same skill already kept for this posting        -> rejected (duplicate)

Kept skills go to the main file (same columns as data/extracted/skill_statements_sample.csv, plus level,
category, grounded, model); every rejected item goes to a *_rejected.csv file with its reason.

    python src/gemini_extraction.py --limit 5                 # quick test on 5 sample postings
    python src/gemini_extraction.py --show 3884429684         # one posting, kept and rejected, printed
    python src/gemini_extraction.py --source golden           # the 100-posting golden set (evaluation)
    python src/gemini_extraction.py                           # all 400 sample postings (cached, resumable)
    python src/gemini_extraction.py --dry-run --limit 1       # print the prompt, call nothing
    python src/gemini_extraction.py --map-topics              # GPU: place kept skills in skill topics

Model: the extraction_llm block of config.yaml if present, else Gemini 3.5 Flash-Lite (free tier).
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import ROOT, load_config  # noqa: E402
from llm import LLM, LLMError  # noqa: E402

PROMPT = ROOT / "prompts/skill_extraction_structured.txt"
OUT = {"sample": ROOT / "data/extracted/skill_statements_gemini.csv",
       "golden": ROOT / "data/golden_set/gemini_structured_extraction.csv"}
RUN_LOG = ROOT / "outputs/eval/gemini_extraction_runs.csv"
COLUMNS = ["statement_id", "job_id", "title", "company_name", "statement", "statement_norm", "method",
           "trigger_type", "trigger", "section", "confidence", "kind", "raw_span", "sentence",
           "level", "category", "grounded", "model"]
REJECT_COLUMNS = ["job_id", "title", "item", "model_type", "reason", "evidence", "section", "level", "grounded"]

TYPES = ["skill", "task", "requirement", "other"]
SECTIONS = ["requirements", "preferred", "responsibilities", "about", "other"]
LEVELS = ["required", "preferred", "unspecified"]
CATEGORIES = ["knowledge", "technique", "tool", "language", "competency", "none"]
MAX_WORDS = 6
MAX_CHARS = 30000  # longest sample posting is about 15,800 characters

SCHEMA = {
    "type": "OBJECT",
    "properties": {"items": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {"item": {"type": "STRING"}, "type": {"type": "STRING", "enum": TYPES},
                       "evidence": {"type": "STRING"}, "section": {"type": "STRING", "enum": SECTIONS},
                       "level": {"type": "STRING", "enum": LEVELS},
                       "category": {"type": "STRING", "enum": CATEGORIES}},
        "required": ["item", "type", "evidence", "section", "level", "category"],
        "propertyOrdering": ["item", "type", "evidence", "section", "level", "category"]}}},
    "required": ["items"],
}

REQUIREMENT_RE = re.compile(
    r"\b(degree|bachelor'?s?|master's|masters? degree|mba|ph\.?d|doctorate|diploma|ged|associate'?s degree|"
    r"\d+\+?\s*(years?|yrs?)|years? of experience|licen[cs]e[ds]?|certificat(e|ion)s?|certified|"
    r"clearance|background check|drug (test|screen)|work authori[sz]ation|visa|citizenship|"
    r"shifts?|weekends?|overtime|on[- ]call|willing(ness)? to (travel|relocate)|travel (up to|required|\d+)|"
    r"\d+\s*% travel|relocat\w*|lift(ing)? (up to )?\d+|\d+\s*(lbs?|pounds)|"
    r"standing|valid driver)\b", re.IGNORECASE)
OTHER_RE = re.compile(
    r"\b(salary|wages?|401\(?k\)?|paid time off|pto|vacation days|equal opportunity|eeo|affirmative action|"
    r"employee discount)\b", re.IGNORECASE)
# Verbs that start duty phrases but almost never start the name of a skill. Kept short on purpose:
# words like "design", "process", "report" or "lead" also begin real skills ("design thinking",
# "process improvement", "report writing", "lead generation"), so the model's own type label decides those.
DUTY_VERBS = {"answer", "prepare", "supervise", "ensure", "perform", "provide", "assist", "coordinate",
              "conduct", "oversee", "handle", "respond", "greet", "deliver", "complete", "monitor", "maintain",
              "manage", "develop", "implement", "operate", "review", "establish", "identify", "collaborate",
              "help", "serve", "assemble", "inspect", "organize", "organise", "analyze", "analyse", "attend",
              "participate", "communicate", "resolve", "execute", "oversee", "facilitate", "administer"}


# ---------------------------------------------------------------- inputs
def load_postings(source: str) -> pd.DataFrame:
    if source == "golden":
        g = pd.read_excel(ROOT / "data/golden_set/golden_dataset.xlsx")
        return pd.DataFrame({"job_id": g["job_id"].astype(str), "title": g["Title"].astype(str),
                             "company_name": g["Company"].astype(str),
                             "description": g["Job description (full text)"].astype(str)})
    p = pd.read_csv(ROOT / "data/raw/sample_postings.csv")
    p["job_id"] = p["job_id"].astype(str)
    for c in ("title", "company_name", "description"):
        p[c] = p[c].fillna("").astype(str)
    return p[["job_id", "title", "company_name", "description"]]


def llm_from_config(cfg: dict, model: str | None = None, provider: str | None = None) -> LLM:
    base = {**cfg.get("llm", {}), "provider": "gemini", "model": "gemini-3.5-flash-lite", "temperature": 0,
            "max_tokens": 8192}
    base.update(cfg.get("extraction_llm", {}) or {})
    if provider:
        base["provider"] = provider
    if model:
        base["model"] = model
    return LLM(base)


def build_prompt(title: str, description: str) -> str:
    return PROMPT.read_text().format(title=title, description=description[:MAX_CHARS])


# ---------------------------------------------------------------- text helpers
_SAME_LEN = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2010": "-",
                           "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u00a0": " "})


def norm(s: str) -> str:
    return " ".join(str(s).translate(_SAME_LEN).lower().split())


def skill_key(s: str) -> str:
    """Key for duplicate checks: lower case, punctuation removed, simple plural folding."""
    words = re.findall(r"[a-z0-9+#]+", norm(s))
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words)


def find_span(text: str, quote: str):
    """(start, end) of the quote in the text, ignoring case, quote style, dashes and spacing; None if absent."""
    q = norm(quote).strip(" .,;:!?\"'()[]")
    if len(q) < 2:
        return None
    pattern = r"\s+".join(re.escape(w) for w in q.split())
    m = re.search(pattern, str(text).translate(_SAME_LEN), re.IGNORECASE)
    return (m.start(), m.end()) if m else None


def sentence_around(text: str, start: int, end: int) -> str:
    left = max(text.rfind(c, 0, start) for c in ".!?\n")
    rights = [i for i in (text.find(c, end) for c in ".!?\n") if i != -1]
    right = min(rights) if rights else len(text)
    return " ".join(text[left + 1:right + 1].split())


def ground(item: str, evidence: str, text: str):
    """('exact' | 'item_only' | 'no', span as written in the posting, its sentence)."""
    span = find_span(text, evidence)
    if span:
        return "exact", text[span[0]:span[1]], sentence_around(text, *span)
    span = find_span(text, item)
    if span:
        return "item_only", text[span[0]:span[1]], sentence_around(text, *span)
    return "no", str(evidence), ""


def rule_check(item: str, title: str, company: str) -> str | None:
    """Reason to reject an item the model called a skill, or None if it passes."""
    words = item.split()
    if not words or len(words) > MAX_WORDS:
        return "not atomic (more than 6 words)" if words else "empty"
    if len(words) > 1 and words[0].lower() in DUTY_VERBS:
        return "task phrasing (starts with a duty verb)"
    if REQUIREMENT_RE.search(item):
        return "requirement (degree, licence, years, schedule, travel, physical)"
    if OTHER_RE.search(item):
        return "other (pay, benefits, legal text)"
    k = skill_key(item)
    if k and (k == skill_key(title) or k == skill_key(company)):
        return "job title or company name"
    return None


def confidence(grounded: str, section: str, level: str) -> str:
    if grounded == "exact" and (section in ("requirements", "preferred") or level in ("required", "preferred")):
        return "high"
    return "medium"


# ---------------------------------------------------------------- extraction
def _clean(v, allowed, default):
    v = str(v or "").strip().lower()
    return v if v in allowed else default


def call_model(llm: LLM, post) -> list:
    prompt = build_prompt(post.title, post.description)
    try:
        out = llm.complete_json(prompt, tag="extraction_gemini_skills", schema=SCHEMA)
    except LLMError as e:
        if "Unparseable" not in str(e):
            raise
        # one retry with a nudge toward a shorter answer (a different cache key, so a real new call)
        out = llm.complete_json(prompt, tag="extraction_gemini_skills_retry", schema=SCHEMA,
                                system="If the list is long, keep each item short so the JSON is complete.")
    items = out.get("items", []) if isinstance(out, dict) else out
    return items if isinstance(items, list) else []


def process(items: list, post, model_name: str):
    """Apply the evidence check and the rules. Returns (kept rows, rejected rows)."""
    text = str(post.description)
    kept, rejected, seen = [], [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        item = " ".join(str(it.get("item", "")).split()).strip(" .,;:")
        mtype = _clean(it.get("type"), TYPES, "skill")
        section = _clean(it.get("section"), SECTIONS, "other")
        level = _clean(it.get("level"), LEVELS, "unspecified")
        category = _clean(it.get("category"), CATEGORIES, "none")
        evidence = str(it.get("evidence", ""))
        grounded, raw_span, sentence = ground(item, evidence, text)

        reason = None
        if mtype != "skill":
            reason = f"{mtype} (model)"
        elif grounded == "no":
            reason = "evidence not found in posting"
        else:
            reason = rule_check(item, post.title, post.company_name)
        if reason is None:
            k = skill_key(item)
            if k in seen:
                reason = "duplicate"
            seen.add(k)

        if reason:
            rejected.append({"job_id": post.job_id, "title": post.title, "item": item, "model_type": mtype,
                             "reason": reason, "evidence": evidence, "section": section, "level": level,
                             "grounded": grounded})
            continue
        kept.append({"job_id": post.job_id, "title": post.title, "company_name": post.company_name,
                     "statement": item, "statement_norm": norm(item), "method": "llm",
                     "trigger_type": level, "trigger": category, "section": section,
                     "confidence": confidence(grounded, section, level), "kind": "skill",
                     "raw_span": raw_span, "sentence": sentence, "level": level,
                     "category": "other" if category == "none" else category,
                     "grounded": grounded, "model": model_name})
    for i, r in enumerate(kept, 1):
        r["statement_id"] = f"GEM_{post.job_id}_{i:03d}"
    return kept, rejected


def extract_one(llm: LLM, post):
    return process(call_model(llm, post), post, llm.model)


def run(source="sample", limit=None, job_ids=None, sleep=4.5, model=None, provider=None, dry_run=False,
        show=False):
    cfg = load_config()
    llm = llm_from_config(cfg, model, provider)
    posts = load_postings(source)
    if job_ids:
        posts = posts[posts["job_id"].isin([str(j) for j in job_ids])]
        missing = set(map(str, job_ids)) - set(posts["job_id"])
        if missing:
            print(f"Not found in '{source}': {' '.join(sorted(missing))}")
    if limit:
        posts = posts.head(limit)
    if dry_run:
        p = posts.iloc[0]
        print(build_prompt(p["title"], p["description"]))
        return None
    print(f"Extracting skills with {llm.provider}/{llm.model}: {len(posts)} postings from '{source}'")

    kept_all, rej_all, failed = [], [], []
    for n, post in enumerate(posts.itertuples(index=False), 1):
        hits = llm.cache_hits
        try:
            kept, rej = extract_one(llm, post)
        except Exception as e:  # one failure never stops the run; successes are cached, so re-run retries
            failed.append(post.job_id)
            print(f"[{n}/{len(posts)}] {post.job_id} FAILED: {str(e)[:150]}")
            continue
        kept_all += kept
        rej_all += rej
        cached = llm.cache_hits > hits
        print(f"[{n}/{len(posts)}] {post.job_id} {str(post.title)[:42]:42s} {len(kept):3d} skills kept, "
              f"{len(rej):3d} left out{' (cached)' if cached else ''}")
        if show:
            for r in kept:
                print(f"      + {r['statement']:40s} {r['confidence']:6s} {r['category']:10s} \"{r['raw_span'][:60]}\"")
            for r in rej:
                print(f"      - {r['item']:40s} {r['reason']}")
        if not cached and sleep:
            time.sleep(sleep)

    kept_df = pd.DataFrame(kept_all, columns=COLUMNS)
    rej_df = pd.DataFrame(rej_all, columns=REJECT_COLUMNS)
    if not job_ids and not limit:  # a full run replaces the files; partial runs never overwrite them
        out = OUT[source]
    else:
        out = OUT[source].with_name(OUT[source].stem + "_partial.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    kept_df.to_csv(out, index=False)
    rej_df.to_csv(out.with_name(out.stem + "_rejected.csv"), index=False)

    print(f"\nKept {len(kept_df):,} skills for {kept_df['job_id'].nunique()} postings -> {out}")
    print(f"Left out {len(rej_df):,} items -> {out.with_name(out.stem + '_rejected.csv')}")
    if len(rej_df):
        for reason, c in rej_df["reason"].value_counts().items():
            print(f"    {c:5d}  {reason}")
    if len(kept_df):
        print("Kept skills by evidence: " + ", ".join(f"{k} {v}" for k, v in kept_df["grounded"].value_counts().items()))
        print("Kept skills by category: " + ", ".join(f"{k} {v}" for k, v in kept_df["category"].value_counts().items()))
    if failed:
        print(f"FAILED postings ({len(failed)}): {' '.join(failed)}  -> run the same command again to retry")
    print(f"LLM cache hits: {llm.cache_hits}. Token log: {llm.token_log}")

    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    row = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": source,
           "model": llm.model, "postings": len(posts), "failed": len(failed), "kept": len(kept_df),
           "rejected": len(rej_df),
           "skills_per_posting": round(len(kept_df) / max(kept_df["job_id"].nunique(), 1), 1),
           **{f"rejected_{k}": int(v) for k, v in rej_df["reason"].value_counts().items()}}
    pd.concat([pd.read_csv(RUN_LOG) if RUN_LOG.exists() else pd.DataFrame(), pd.DataFrame([row])]
              ).to_csv(RUN_LOG, index=False)
    return kept_df, rej_df


# ---------------------------------------------------------------- topic placement (GPU)
def map_topics(source: str, min_sim: float):
    """Embed each kept skill with Qwen and place it in the closest skill topic (needs a GPU)."""
    from initiative_engine import QueryEmbedder

    cfg = load_config()
    path = OUT[source]
    df = pd.read_csv(path)
    s = cfg["skills"]
    emb = np.load(ROOT / s["embeddings_npy"], mmap_mode="r")
    lab = np.load(ROOT / s["labels_npy"])
    tax = pd.read_csv(ROOT / s["taxonomy_csv"])
    ids, cents = [], []
    for t in tax["skill_id"]:
        idx = np.where(lab == t)[0]
        if len(idx):
            v = np.asarray(emb[idx]).mean(0)
            ids.append(t)
            cents.append(v / np.linalg.norm(v))
    C = np.stack(cents)
    qe = QueryEmbedder(cfg)
    if not qe.gpu_available():
        sys.exit("No GPU visible: run --map-topics on an Explorer GPU node.")
    V = qe.encode_raw(df["statement"].astype(str).tolist())
    V = V / np.linalg.norm(V, axis=1, keepdims=True)
    sims = V @ C.T
    best = sims.argmax(1)
    df["topic"] = np.array(ids)[best]
    df["topic_sim"] = sims[np.arange(len(df)), best].round(3)
    df.loc[df["topic_sim"] < min_sim, "topic"] = -1
    df.to_csv(path, index=False)
    print(f"Placed {int((df['topic'] >= 0).sum()):,} of {len(df):,} skills in a topic (similarity >= {min_sim}) -> {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=["sample", "golden"], default="sample")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--job-ids", nargs="*")
    ap.add_argument("--show", metavar="JOB_ID", nargs="*", help="print kept and left-out items for these postings")
    ap.add_argument("--sleep", type=float, default=4.5, help="seconds between uncached calls (free-tier pace)")
    ap.add_argument("--model")
    ap.add_argument("--provider")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--map-topics", action="store_true")
    ap.add_argument("--min-sim", type=float, default=0.6)
    a = ap.parse_args()
    if a.map_topics:
        map_topics(a.source, a.min_sim)
    elif a.show is not None:
        run(a.source, None, a.show or None, a.sleep, a.model, a.provider, show=True)
    else:
        run(a.source, a.limit, a.job_ids, a.sleep, a.model, a.provider, a.dry_run)

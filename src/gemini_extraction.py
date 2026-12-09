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
    python src/gemini_extraction.py --variant v3 --source golden                  # bake-off candidate
    python src/gemini_extraction.py --variant v3 --source golden --model <name>   # another model
    python src/gemini_extraction.py --list-models             # Gemini models this key can use

Golden runs write data/golden_set/extraction_<variant>_<model>.csv (one file per candidate); sample runs write
data/extracted/skill_statements_gemini.csv, which the app reads.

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
from llm import LLM, LLMError, QuotaExhausted  # noqa: E402

VARIANTS = {
    # strict: capabilities only; duties and certifications are left out
    "strict": {"prompt": ROOT / "prompts/skill_extraction_structured.txt", "keep_certifications": False},
    # v3: also abilities that duties describe, in skill form, and certifications the worker holds
    "v3": {"prompt": ROOT / "prompts/skill_extraction_v3.txt", "keep_certifications": True},
    # sprint2: the Sprint 2 prompt exactly as it was (a plain list of skill names), run in batch; no rules and
    # no evidence filter, so its results stay comparable with the Sprint 2 run. Evidence is still located.
    "sprint2": {"prompt": ROOT / "prompts/skill_extraction_prompt.txt", "keep_certifications": True,
                "faithful": True},
}
PROMPT = VARIANTS["strict"]["prompt"]
DEFAULT_MODEL = "gemini-3.5-flash-lite"
SAMPLE_OUT = ROOT / "data/extracted/skill_statements_gemini.csv"
GOLDEN_DIR = ROOT / "data/golden_set"
LEGACY_GOLDEN = GOLDEN_DIR / "gemini_structured_extraction.csv"   # first strict run, kept for comparison
RUN_LOG = ROOT / "outputs/eval/gemini_extraction_runs.csv"
COLUMNS = ["statement_id", "job_id", "title", "company_name", "statement", "statement_norm", "method",
           "trigger_type", "trigger", "section", "confidence", "kind", "raw_span", "sentence",
           "level", "category", "grounded", "model", "variant"]
REJECT_COLUMNS = ["job_id", "title", "item", "model_type", "reason", "evidence", "section", "level", "grounded"]

TYPES = ["skill", "task", "requirement", "other"]
SECTIONS = ["requirements", "preferred", "responsibilities", "about", "other"]
LEVELS = ["required", "preferred", "unspecified"]
CATEGORIES = ["knowledge", "technique", "tool", "language", "certification", "competency", "none"]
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
    r"\d+\+?\s*(years?|yrs?)|years? of experience|licen[cs]e[ds]?|"
    r"clearance|background check|drug (test|screen)|work authori[sz]ation|visa|citizenship|"
    r"shifts?|weekends?|overtime|on[- ]call|willing(ness)? to (travel|relocate)|travel (up to|required|\d+)|"
    r"\d+\s*% travel|relocat\w*|lift(ing)? (up to )?\d+|\d+\s*(lbs?|pounds)|"
    r"standing|valid driver)\b", re.IGNORECASE)
CERT_RE = re.compile(r"\b(certificat(e|ion)s?|certified)\b", re.IGNORECASE)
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


def slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def output_path(source: str, variant: str, model: str) -> Path:
    """Sample runs feed the app (one main file); golden runs keep one file per variant and model for the bake-off."""
    if source == "sample":
        return SAMPLE_OUT
    return GOLDEN_DIR / f"extraction_{variant}_{slug(model)}.csv"


def llm_from_config(cfg: dict, model: str | None = None, provider: str | None = None) -> LLM:
    base = {**cfg.get("llm", {}), "provider": "gemini", "model": DEFAULT_MODEL, "temperature": 0,
            "max_tokens": 8192}
    base.update(cfg.get("extraction_llm", {}) or {})
    if provider:
        base["provider"] = provider
    if model:
        base["model"] = model
    return LLM(base)


def build_prompt(title: str, description: str, variant: str = "strict") -> str:
    template = VARIANTS[variant]["prompt"].read_text(encoding="utf-8")
    if VARIANTS[variant].get("faithful"):  # Sprint 2 script: prompt, a new line, then the description
        return template + "\n" + description[:MAX_CHARS]
    return template.format(title=title, description=description[:MAX_CHARS])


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


def rule_check(item: str, title: str, company: str, keep_certifications: bool = False) -> str | None:
    """Reason to reject an item the model called a skill, or None if it passes."""
    words = item.split()
    if not words or len(words) > MAX_WORDS:
        return "not atomic (more than 6 words)" if words else "empty"
    if len(words) > 1 and words[0].lower() in DUTY_VERBS:
        return "task phrasing (starts with a duty verb)"
    if REQUIREMENT_RE.search(item) or (CERT_RE.search(item) and not keep_certifications):
        return "requirement (degree, licence, years, schedule, travel, physical)"
    if OTHER_RE.search(item):
        return "other (pay, benefits, legal text)"
    k = skill_key(item)
    if k and (k == skill_key(title) or k == skill_key(company)):
        return "job title or company name"
    return None


def brand_case(item: str, span: str) -> str:
    """Restore the posting's own spelling of brand-style names the model lower-cased
    ("drchrono" -> "DrChrono", "sql" -> "SQL"); ordinary words keep the model's lower case."""
    m = re.search(re.escape(item), span, re.IGNORECASE) if item else None
    if not m:
        return item
    written = m.group(0)
    if written == item:
        return item
    words = written.split()
    mixed = any(w not in (w.lower(), w.upper(), w.capitalize()) for w in words)   # DrChrono, QuickBooks
    acronym = len(words) == 1 and written.isupper() and 2 <= len(written) <= 6     # SQL, SAP, GAAP
    return written if (mixed or acronym) else item


def confidence(grounded: str, section: str, level: str) -> str:
    if grounded == "exact" and (section in ("requirements", "preferred") or level in ("required", "preferred")):
        return "high"
    return "medium"


# ---------------------------------------------------------------- extraction
def _clean(v, allowed, default):
    v = str(v or "").strip().lower()
    return v if v in allowed else default


def call_model(llm: LLM, post, variant: str = "strict") -> list:
    prompt = build_prompt(post.title, post.description, variant)
    if VARIANTS[variant].get("faithful"):
        out = llm.complete_json(prompt, tag="extraction_gemini_sprint2",
                                schema={"type": "ARRAY", "items": {"type": "STRING"}})
        names = out if isinstance(out, list) else out.get("skills", []) if isinstance(out, dict) else []
        return [{"item": n, "type": "skill", "evidence": n, "section": "other", "level": "unspecified",
                 "category": "none"} for n in names if isinstance(n, str)]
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


def process(items: list, post, model_name: str, variant: str = "strict"):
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
        if VARIANTS[variant].get("faithful"):
            reason = None if item else "empty"
        elif mtype != "skill":
            reason = f"{mtype} (model)"
        elif grounded == "no":
            reason = "evidence not found in posting"
        else:
            reason = rule_check(item, post.title, post.company_name, VARIANTS[variant]["keep_certifications"])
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
        item = brand_case(item, raw_span)
        kept.append({"job_id": post.job_id, "title": post.title, "company_name": post.company_name,
                     "statement": item, "statement_norm": norm(item), "method": "llm",
                     "trigger_type": level, "trigger": category, "section": section,
                     "confidence": confidence(grounded, section, level), "kind": "skill",
                     "raw_span": raw_span, "sentence": sentence, "level": level,
                     "category": "other" if category == "none" else category,
                     "grounded": grounded, "model": model_name, "variant": variant})
    for i, r in enumerate(kept, 1):
        r["statement_id"] = f"GEM_{post.job_id}_{i:03d}"
    return kept, rejected


def is_cached(llm: LLM, post, variant: str = "strict") -> bool:
    """True if this posting's answer is already in the cache, so processing it makes no API call."""
    prompt = build_prompt(post.title, post.description, variant)
    if VARIANTS[variant].get("faithful"):
        return llm._cache_path(prompt, "", True, {"type": "ARRAY", "items": {"type": "STRING"}}).exists()
    return (llm._cache_path(prompt, "", True, SCHEMA).exists()
            or llm._cache_path(prompt, "If the list is long, keep each item short so the JSON is complete.",
                               True, SCHEMA).exists())


def extract_one(llm: LLM, post, variant: str = "strict"):
    return process(call_model(llm, post, variant), post, llm.model, variant)


def run(source="sample", limit=None, job_ids=None, sleep=None, model=None, provider=None, dry_run=False,
        show=False, variant="strict", cache_only=False):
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
        print(build_prompt(p["title"], p["description"], variant))
        return None
    if sleep is None:  # free-tier pace: Flash-Lite allows more requests a minute than larger models
        sleep = 4.5 if "lite" in llm.model else 7.0
    print(f"Extracting skills ({variant}) with {llm.provider}/{llm.model}: {len(posts)} postings from '{source}'")

    kept_all, rej_all, failed, pending = [], [], [], []
    stopped = None
    try:
        for n, post in enumerate(posts.itertuples(index=False), 1):
            if cache_only and not is_cached(llm, post, variant):
                pending.append(post.job_id)
                continue
            hits = llm.cache_hits
            try:
                kept, rej = extract_one(llm, post, variant)
            except QuotaExhausted as e:  # no point retrying today: stop, keep everything done so far
                stopped = str(e)
                pending += [p.job_id for p in posts.iloc[n - 1:].itertuples(index=False)]
                print(f"[{n}/{len(posts)}] {post.job_id} STOPPED: {e}")
                break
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
    except KeyboardInterrupt:  # Ctrl+C: still write what was done
        stopped = "interrupted"
        print("\nInterrupted: saving what was done so far.")

    kept_df = pd.DataFrame(kept_all, columns=COLUMNS)
    rej_df = pd.DataFrame(rej_all, columns=REJECT_COLUMNS)
    full = output_path(source, variant, llm.model)
    complete = not (job_ids or limit or failed or pending or stopped)
    out = full if not job_ids and not limit else full.with_name(full.stem + "_partial.csv")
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
    if pending:
        print(f"Not processed yet ({len(pending)}): run the same command again"
              + (" after the quota resets (midnight Pacific time)" if stopped and "quota" in stopped else ""))
    print("Status: COMPLETE, all postings processed." if complete else
          f"Status: INCOMPLETE, {len(failed) + len(pending)} postings still to do; the file holds the rest.")
    print(f"LLM cache hits: {llm.cache_hits}. Token log: {llm.token_log}")

    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    row = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": source,
           "variant": variant, "model": llm.model, "postings": len(posts), "failed": len(failed),
           "pending": len(pending), "complete": complete, "kept": len(kept_df),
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
    path = SAMPLE_OUT if source == "sample" else LEGACY_GOLDEN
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


def list_models():
    """Gemini models this API key can use for generateContent."""
    import os

    import requests
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                     params={"key": os.environ.get("GEMINI_API_KEY", ""), "pageSize": 200}, timeout=60)
    r.raise_for_status()
    for m in r.json().get("models", []):
        if "generateContent" in m.get("supportedGenerationMethods", []):
            print(m["name"].removeprefix("models/"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=["sample", "golden"], default="sample")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--job-ids", nargs="*")
    ap.add_argument("--show", metavar="JOB_ID", nargs="*", help="print kept and left-out items for these postings")
    ap.add_argument("--variant", choices=list(VARIANTS), default="strict")
    ap.add_argument("--sleep", type=float, default=None, help="seconds between uncached calls (default by model)")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--cache-only", action="store_true",
                    help="no API calls: write the output from cached answers and list what is still missing")
    ap.add_argument("--model")
    ap.add_argument("--provider")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--map-topics", action="store_true")
    ap.add_argument("--min-sim", type=float, default=0.6)
    a = ap.parse_args()
    if a.list_models:
        list_models()
    elif a.map_topics:
        map_topics(a.source, a.min_sim)
    elif a.show is not None:
        run(a.source, None, a.show or None, a.sleep, a.model, a.provider, show=True, variant=a.variant)
    else:
        run(a.source, a.limit, a.job_ids, a.sleep, a.model, a.provider, a.dry_run, variant=a.variant,
            cache_only=a.cache_only)

"""Data logic behind the Job Posting Analyzer page: how skills were extracted from one posting,
which taxonomy topics they map to, and what seniority the skill profile suggests.

Everything here reads existing files (no GPU, no LLM), so the page runs on a laptop.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONF_RANK = {"high": 3, "medium": 2, "low": 1}

EXTRACTION_STEPS = [
    ("Text repair", "fixes line breaks, bullets and glued words, keeping character offsets"),
    ("Section detection", "labels each part of the posting: requirements, responsibilities, benefits, legal ..."),
    ("spaCy parse", "en_core_web_sm: tokens, part-of-speech tags, dependency parse, noun chunks, entities"),
    ("Rule layer", "trigger phrases such as 'experience with', 'proficient in', 'ability to'; '... skills' phrases; "
                   "tool, certification and soft-skill dictionaries; ESCO knowledge labels"),
    ("NLP layer", "verb-object rules ('analyze customer data' -> data analysis), validated noun phrases, list items"),
    ("Filtering", "rejects company names, places, job titles, degrees, durations, benefits and legal text"),
    ("Normalisation", "splits lists, shares heads ('verbal and written communication'), aliases, dedupe"),
    ("Confidence", "high = found by a trigger phrase; medium = noun phrase inside a requirements section; "
                   "low = noun phrase anywhere else. Only high and medium go on to embedding and clustering"),
]


class PostingAnalyzer:
    def __init__(self, cfg: dict):
        s = cfg["skills"]
        self.posts = pd.read_csv(ROOT / "data/raw/sample_postings.csv")
        self.stm = pd.read_csv(ROOT / "data/extracted/skill_statements_sample.csv")

        u = pd.read_csv(ROOT / s["statements_csv"])
        lab = np.load(ROOT / s["labels_npy"])
        lookup = {str(t).strip().lower(): int(l) for t, l in zip(u["statement"], lab)}
        topic = self.stm["statement"].astype(str).str.strip().str.lower().map(lookup)
        topic = topic.fillna(self.stm["statement_norm"].astype(str).str.strip().str.lower().map(lookup))
        self.stm["topic"] = topic.where(topic >= 0)

        tax = pd.read_csv(ROOT / s["taxonomy_csv"])
        override = s.get("hierarchy_override_csv")
        if override and (ROOT / override).exists():
            h = pd.read_csv(ROOT / override).set_index("skill_id")
            tax["parent_group"] = tax["skill_id"].map(h["parent_group"]).fillna(tax["parent_group"])
            tax["top_level_domain"] = tax["skill_id"].map(h["top_level_domain"]).fillna(tax["top_level_domain"])
        self.tax = tax.set_index("skill_id")
        from initiative_engine import requirement_ids
        self.requirement_ids = requirement_ids(cfg)

        gem_path = ROOT / "data/extracted/skill_statements_gemini.csv"
        self.gem = None
        if gem_path.exists():
            g = pd.read_csv(gem_path)
            g["job_id"] = pd.to_numeric(g["job_id"], errors="coerce")
            if "topic" not in g:
                g["topic"] = np.nan
            g["topic"] = g["topic"].where(g["topic"] >= 0)
            # The final skill taxonomy is built on these Gemini statements: map every mention to its unique
            # statement's topic (mention -> statement_id -> row of statements_csv -> label). The topic column saved
            # by gemini_extraction.py is the nearest topic of the earlier Rule + NLP taxonomy, so it is replaced.
            if s.get("postings_csv") and (ROOT / s["postings_csv"]).exists():
                links = pd.read_csv(ROOT / s["postings_csv"], usecols=["statement_id", "mention_id"])
                by_stmt = dict(zip(u["statement_id"], lab)) if "statement_id" in u else {}
                by_mention = {m: by_stmt.get(sid, -1) for m, sid in zip(links["mention_id"], links["statement_id"])}
                t = g["statement_id"].map(by_mention)
                g["topic"] = t.where(t >= 0)
            self.gem = g
        # The final taxonomy uses Gemini statements, so the page shows Gemini by default; Rule + NLP stays for
        # comparison (its statements map to a topic only where the same text was also extracted by Gemini).
        self.default_method = "gemini" if self.gem is not None and s.get("postings_csv") else "rule"

        sen = cfg.get("seniority", {})
        self.pred = (pd.read_csv(ROOT / sen["predictions_csv"]).set_index("job_id")
                     if sen.get("predictions_csv") and (ROOT / sen["predictions_csv"]).exists() else None)
        self.model = (joblib.load(ROOT / sen["model"])
                      if sen.get("model") and (ROOT / sen["model"]).exists() else None)

    # ---------- lists ----------
    def postings(self, family: str | None = None, level: str | None = None) -> pd.DataFrame:
        p = self.posts
        if family and family != "All":
            p = p[p["job_family"] == family]
        if level and level != "All":
            p = p[p["experience_level"] == level]
        return p[["job_id", "title", "company_name", "job_family", "experience_level"]]

    # ---------- one posting ----------
    def statements(self, job_id, include_low: bool = False, method: str = "rule") -> pd.DataFrame:
        src = self.gem if method == "gemini" else self.stm
        if src is None:
            return pd.DataFrame(columns=list(self.stm.columns) + ["skill_topic", "group", "domain", "requirement",
                                                                 "how_found"])
        d = src[src["job_id"] == job_id].copy()
        if not include_low:
            d = d[d["confidence"] != "low"]
        d["skill_topic"] = d["topic"].map(lambda t: self.tax["skill_name"].get(int(t)) if pd.notna(t) else None)
        d["group"] = d["topic"].map(lambda t: self.tax["parent_group"].get(int(t)) if pd.notna(t) else None)
        d["domain"] = d["topic"].map(lambda t: self.tax["top_level_domain"].get(int(t)) if pd.notna(t) else None)
        d["requirement"] = d["topic"].map(lambda t: pd.notna(t) and int(t) in self.requirement_ids)
        if method == "gemini":
            d["how_found"] = ("Gemini: " + d["category"].fillna("").astype(str) + ", "
                              + d["level"].fillna("").astype(str)
                              + np.where(d["grounded"] == "exact", "", ", quote paraphrased"))
        else:
            d["how_found"] = np.where(d["method"] == "trigger", "trigger: " + d["trigger"].fillna("").astype(str),
                                      "noun phrase")
        return d

    def topic_summary(self, job_id, method: str | None = None) -> pd.DataFrame:
        d = self.statements(job_id, method=method or self.default_method)
        d = d[d["skill_topic"].notna()]
        return (d.groupby(["domain", "group", "skill_topic"], dropna=False)
                 .agg(statements=("statement", "count"),
                      examples=("statement", lambda x: "; ".join(list(dict.fromkeys(x))[:3])))
                 .reset_index().sort_values(["domain", "group", "statements"], ascending=[True, True, False]))

    def seniority(self, job_id) -> dict | None:
        if self.pred is None or job_id not in self.pred.index:
            return None
        r = self.pred.loc[job_id]
        probs = {b: float(r[f"p_{b.lower()}"]) for b in ("Junior", "Mid", "Senior") if f"p_{b.lower()}" in r}
        out = {"predicted": r["predicted"], "actual_level": r["experience_level"],
               "actual_band": r["band"] if isinstance(r["band"], str) else None,
               "probs": probs, "cross_validated": bool(r["cross_validated"]), "drivers": []}
        if self.model is not None:
            cols = self.model["columns"]
            present = set(self.statements(job_id, method=self.default_method)["topic"].dropna().astype(int))
            x = np.array([1.0 if c in present else 0.0 for c in cols])
            ci = list(self.model["classes"]).index(out["predicted"])
            contrib = self.model["model"].coef_[ci] * x
            for j in np.argsort(-contrib)[:5]:
                if contrib[j] > 0:
                    out["drivers"].append((self.tax["skill_name"].get(cols[j], cols[j]), round(float(contrib[j]), 2)))
        return out

    def highlighted_description(self, job_id, include_low: bool = False, method: str = "rule") -> str:
        """Posting text with every extracted span marked, coloured by confidence (HTML-safe)."""
        post = self.posts[self.posts["job_id"] == job_id].iloc[0]
        text = html.escape(str(post["description"]))
        d = self.statements(job_id, include_low=include_low, method=method)
        best = {}
        for span, conf in zip(d["raw_span"].astype(str), d["confidence"]):
            span = span.strip()
            if len(span) < 3 or span == "nan":
                continue
            k = html.escape(span).lower()
            if CONF_RANK.get(conf, 0) > CONF_RANK.get(best.get(k), 0):
                best[k] = conf
        if best:
            keys = sorted(best, key=len, reverse=True)[:300]
            pattern = re.compile("|".join(re.escape(k) for k in keys), re.IGNORECASE)
            text = pattern.sub(lambda m: f'<mark class="{best.get(m.group(0).lower(), "low")}">{m.group(0)}</mark>', text)
        return text.replace("$", "&#36;")  # stop Streamlit's markdown reading "$..$" as maths

    def extraction_stats(self, job_id, method: str | None = None) -> dict:
        d = self.statements(job_id, include_low=True, method=method or self.default_method)
        return {"total": len(d), "kept": int((d["confidence"] != "low").sum()),
                "mapped": int(d[d["confidence"] != "low"]["skill_topic"].notna().sum()),
                "by_method": d["method"].value_counts().to_dict() if len(d) else {},
                "by_section": d["section"].value_counts().to_dict(),
                "by_confidence": d["confidence"].value_counts().to_dict()}

    # ---------- Rule + NLP vs Gemini ----------
    def has_gemini(self, job_id=None) -> bool:
        if self.gem is None:
            return False
        return job_id is None or bool((self.gem["job_id"] == job_id).any())

    def compare(self, job_id) -> dict:
        """Kept statements from both extractors for one posting, split into shared and unique."""
        from compare_extractors import lexical_match
        r = list(dict.fromkeys(self.statements(job_id, method="rule")["statement"].astype(str)))
        g = list(dict.fromkeys(self.statements(job_id, method="gemini")["statement"].astype(str)))
        g_hit = [any(lexical_match(x, y) for y in r) for x in g]
        r_hit = [any(lexical_match(y, x) for x in g) for y in r]
        return {"both": [x for x, h in zip(g, g_hit) if h],
                "gemini_only": [x for x, h in zip(g, g_hit) if not h],
                "rule_only": [y for y, h in zip(r, r_hit) if not h],
                "n_rule": len(r), "n_gemini": len(g)}


def live_extract(cfg: dict, title: str, text: str):
    """Run the skills-only Gemini extractor on pasted text (internet and API key; no GPU).
    Returns (kept skills, items left out with their reasons) as DataFrames."""
    from types import SimpleNamespace

    from gemini_extraction import COLUMNS, REJECT_COLUMNS, extract_one, llm_from_config

    ex = cfg.get("extraction_llm", {}) or {}
    llm = llm_from_config(cfg)
    post = SimpleNamespace(job_id="live", title=title or "Untitled role", company_name="", description=text)
    kept, rejected = extract_one(llm, post, ex.get("variant", "strict"))
    return pd.DataFrame(kept, columns=COLUMNS), pd.DataFrame(rejected, columns=REJECT_COLUMNS)


def highlight_text(text: str, spans: list[tuple[str, str]]) -> str:
    """HTML-safe text with each (span, confidence) marked."""
    out = html.escape(str(text))
    best = {}
    for span, conf in spans:
        k = html.escape(str(span).strip()).lower()
        if len(k) >= 3 and CONF_RANK.get(conf, 0) > CONF_RANK.get(best.get(k), 0):
            best[k] = conf
    if best:
        keys = sorted(best, key=len, reverse=True)[:300]
        pattern = re.compile("|".join(re.escape(k) for k in keys), re.IGNORECASE)
        out = pattern.sub(lambda m: f'<mark class="{best.get(m.group(0).lower(), "low")}">{m.group(0)}</mark>', out)
    return out.replace("$", "&#36;")

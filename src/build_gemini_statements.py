"""Skill statement table from the Gemini v3 extraction, for the rebuilt skill taxonomy (Harish, Dec 9).

Gemini v3 kept 7,574 skills from the 400 sample postings, each with a verbatim quote and its posting ID. Mentions
of the same skill (same text after lower-casing and collapsing whitespace and edge punctuation) become one
statement; the link table keeps every mention with its posting, so seniority, co-occurrence and the evidence shown
in the demo come straight from the posting IDs, with no matching back to postings.

    python src/build_gemini_statements.py            # any machine: writes the two tables below
    python src/build_gemini_statements.py --embed    # GPU: Qwen3-Embedding-8B vectors for the unique statements
Writes
  data/processed/gemini_unique_statements.csv   one row per unique skill statement (embedding order)
  data/processed/gemini_statement_postings.csv  one row per mention: statement, job_id, quote, sentence, section
  data/processed/gemini_embeddings.npy          (with --embed) float16, row-aligned with the unique table
Then: python src/leiden_sweep.py --side skill_gemini, and src/skill_taxonomy.py (see the pipeline steps in README.md).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/extracted/skill_statements_gemini.csv"
UNIQUE = ROOT / "data/processed/gemini_unique_statements.csv"
LINKS = ROOT / "data/processed/gemini_statement_postings.csv"
EMB = ROOT / "data/processed/gemini_embeddings.npy"


def key(s) -> str:
    s = re.sub(r"[‘’]", "'", str(s)).lower()
    return " ".join(s.split()).strip(" .,;:-()[]\"'")


def mode(s: pd.Series) -> str:
    s = s.dropna().astype(str)
    return s.value_counts().index[0] if len(s) else ""


def build():
    df = pd.read_csv(SRC, dtype={"job_id": str})
    text = df["statement"].fillna(df.get("statement_norm"))
    df["key"] = text.map(key)
    df = df[df["key"].str.len() > 1]
    g = df.groupby("key")
    uniq = pd.DataFrame({
        "statement": g["statement"].agg(mode),
        "n_postings": g["job_id"].nunique(),
        "n_mentions": g.size(),
        "category": g["category"].agg(mode) if "category" in df else "",
        "level": g["level"].agg(mode) if "level" in df else "",
    }).reset_index().sort_values("key").reset_index(drop=True)
    uniq.insert(0, "statement_id", [f"GS{i:05d}" for i in range(len(uniq))])
    sid = dict(zip(uniq["key"], uniq["statement_id"]))
    links = pd.DataFrame({"statement_id": df["key"].map(sid), "mention_id": df["statement_id"], "job_id": df["job_id"],
                          "title": df["title"], "company_name": df["company_name"], "text": df["statement"],
                          "quote": df["raw_span"], "sentence": df["sentence"], "section": df["section"],
                          "level": df.get("level"), "category": df.get("category"), "grounded": df.get("grounded")})
    UNIQUE.parent.mkdir(parents=True, exist_ok=True)
    uniq.to_csv(UNIQUE, index=False)
    links.to_csv(LINKS, index=False)
    print(f"{len(df):,} mentions in {df['job_id'].nunique()} postings -> {len(uniq):,} unique statements "
          f"({(uniq['n_postings'] > 1).sum():,} appear in more than one posting)")
    print(f"Saved {UNIQUE}\nSaved {LINKS}")
    return uniq


def embed():
    from initiative_engine import QueryEmbedder, load_config

    uniq = pd.read_csv(UNIQUE) if UNIQUE.exists() else build()
    qe = QueryEmbedder(load_config())
    if not qe.gpu_available():
        sys.exit("No GPU visible: run --embed on an Explorer GPU node.")
    v = qe.encode_raw(uniq["statement"].astype(str).tolist())
    np.save(EMB, v.astype(np.float16))
    print(f"Saved {v.shape} -> {EMB}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embed", action="store_true")
    a = ap.parse_args()
    embed() if a.embed else build()

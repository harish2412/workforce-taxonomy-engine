"""Precompute everything the demo and evaluation need, so presenting never depends on a GPU.

Run in this order:
  python src/precompute.py --decompose   # any machine with internet + GEMINI_API_KEY (login node or laptop)
  python src/precompute.py --embed       # Explorer GPU node: task statements + all initiative/phrase vectors
  python src/precompute.py --map         # any machine: writes outputs/task_skill_map.csv

Or all at once on a GPU node that has internet:  python src/precompute.py --all
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import ROOT, InitiativeEngine, QueryEmbedder, load_config  # noqa: E402
from llm import LLM  # noqa: E402


def all_initiatives(cfg) -> list[str]:
    gold = pd.read_csv(ROOT / cfg["gold_set"]["csv"])
    return list(dict.fromkeys(gold["initiative_name"].astype(str).tolist() + cfg.get("demo_initiatives", [])))


def decompose(cfg):
    llm = LLM(cfg["llm"])
    template = (ROOT / "prompts/decompose_initiative.txt").read_text()
    inits = all_initiatives(cfg)
    for i, text in enumerate(inits, 1):
        out = llm.complete_json(template.format(initiative=text.strip()), tag="sprint6_decompose")
        print(f"[{i}/{len(inits)}] {text[:70]}... -> {len(out.get('tasks', []))} phrases")
    print(f"Done. Cache hits: {llm.cache_hits}. Token log: {llm.token_log}")


def embed(cfg):
    emb = QueryEmbedder(cfg)
    if not emb.gpu_available():
        sys.exit("No GPU visible. Run this on an Explorer GPU node.")

    # 1. Section A task statements, in our embedding space
    out = ROOT / cfg["tasks"]["embeddings_npy"]
    stm = pd.read_csv(ROOT / cfg["tasks"]["statements_csv"])
    if out.exists() and len(np.load(out, mmap_mode="r")) == len(stm):
        print(f"Task embeddings already present: {out}")
    else:
        vecs = emb.encode_raw(stm["text"].astype(str).tolist())
        out.parent.mkdir(parents=True, exist_ok=True)
        np.save(out, vecs)
        print(f"Saved {vecs.shape} -> {out}")

    # 2. Initiatives + their cached LLM phrases
    llm = LLM(cfg["llm"])
    template = (ROOT / "prompts/decompose_initiative.txt").read_text()
    texts = []
    for text in all_initiatives(cfg):
        texts.append(text.strip())
        try:
            out_json = llm.complete_json(template.format(initiative=text.strip()), tag="sprint6_decompose")
            texts += [p.strip() for p in out_json.get("tasks", []) if isinstance(p, str)]
        except Exception as e:
            print(f"  no phrases for '{text[:50]}...' ({e}); embedding the initiative only")
    texts += [p.strip() for p in cfg.get("demo_skill_phrases", [])]  # main-page skill search examples
    emb.encode(texts, allow_model=True)
    print(f"Query cache now holds {len(emb.cache)} vectors -> {emb.cache_path}")


def write_map(cfg):
    eng = InitiativeEngine(cfg)
    df = eng.task_skill_table()
    out = ROOT / "outputs/task_skill_map.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Saved {len(df)} task-skill links ({eng.tasks.shape[0]} tasks x top 10 skills) -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--decompose", action="store_true")
    ap.add_argument("--embed", action="store_true")
    ap.add_argument("--map", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    a = ap.parse_args()
    cfg = load_config(a.config)
    if not any([a.decompose, a.embed, a.map, a.all]):
        ap.print_help()
    if a.decompose or a.all:
        decompose(cfg)
    if a.embed or a.all:
        embed(cfg)
    if a.map or a.all:
        write_map(cfg)

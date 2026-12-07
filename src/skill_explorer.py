"""Data behind the Skill Explorer page: the final hierarchy, each topic's ESCO results and statements,
and phrase search against topic centroids (cached phrases on a laptop, any phrase on a GPU)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from initiative_engine import MissingEmbedding, QueryEmbedder, requirement_ids

ROOT = Path(__file__).resolve().parents[1]


class SkillExplorer:
    def __init__(self, cfg: dict):
        s = cfg["skills"]
        tax = pd.read_csv(ROOT / s["taxonomy_csv"]).rename(columns={"short_description": "description"})
        override = s.get("hierarchy_override_csv")
        self.hierarchy_source = s["taxonomy_csv"]
        self.domain_desc, self.group_desc = {}, {}
        if override and (ROOT / override).exists():
            h = pd.read_csv(ROOT / override).set_index("skill_id")
            tax["parent_group"] = tax["skill_id"].map(h["parent_group"]).fillna(tax["parent_group"])
            tax["top_level_domain"] = tax["skill_id"].map(h["top_level_domain"]).fillna(tax["top_level_domain"])
            if "domain_description" in h:
                self.domain_desc = dict(zip(h["top_level_domain"], h["domain_description"]))
                self.group_desc = dict(zip(h["parent_group"], h["group_description"]))
            self.hierarchy_source = override
        req = requirement_ids(cfg)
        tax["requirement"] = tax["skill_id"].isin(req)

        ev_path = ROOT / s.get("esco_eval_csv", "outputs/topics/esco_eval_k100.csv")
        if ev_path.exists():
            ev = pd.read_csv(ev_path).rename(columns={"topic": "skill_id"})
            tax = tax.merge(ev[["skill_id", "coverage_0.7", "purity_l1", "top_esco_group_l1", "nearest_esco_skills"]],
                            on="skill_id", how="left")
        self.tax = tax

        stm = pd.read_csv(ROOT / s["statements_csv"])
        lab = np.load(ROOT / s["labels_npy"])
        emb = np.load(ROOT / s["embeddings_npy"], mmap_mode="r")
        self.statements = pd.DataFrame({"statement": stm["statement"].astype(str), "topic": lab})
        ids, vecs = [], []
        for t in tax["skill_id"]:
            idx = np.where(lab == t)[0]
            if len(idx):
                v = np.asarray(emb[idx]).mean(0)
                ids.append(t)
                vecs.append(v / np.linalg.norm(v))
        self.centroid_ids = np.array(ids)
        self.centroids = np.stack(vecs)
        self.embedder = QueryEmbedder(cfg)

    def domains(self) -> pd.DataFrame:
        d = (self.tax.groupby("top_level_domain")
             .agg(topics=("skill_id", "count"), statements=("statement_count", "sum"),
                  requirement=("requirement", "all"))
             .reset_index().sort_values(["requirement", "statements"], ascending=[True, False]))
        d["description"] = d["top_level_domain"].map(self.domain_desc).fillna("")
        return d

    def topic(self, skill_id) -> dict:
        r = self.tax[self.tax["skill_id"] == skill_id].iloc[0].to_dict()
        r["examples"] = self.statements.loc[self.statements["topic"] == skill_id, "statement"].tolist()
        r["group_description"] = self.group_desc.get(r["parent_group"], "")
        return r

    def search(self, phrase: str, k: int = 5):
        """Closest topics to a phrase, or None if it can't be embedded here."""
        try:
            q = self.embedder.encode([phrase])[0]
        except MissingEmbedding:
            return None
        sims = self.centroids @ q
        order = np.argsort(-sims)[:k]
        return [(int(self.centroid_ids[i]), float(sims[i])) for i in order]

    def cached_phrases(self, phrases: list[str]) -> list[str]:
        return [p for p in phrases if self.embedder.has(p)]

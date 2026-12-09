"""Initiative -> tasks -> skills.

1. Decompose:  an LLM (free tier, cached) turns the initiative into 3-6 duty-style task phrases.
               Optional; with it off, the initiative text alone is used.
2. Tasks:      initiative + phrases are embedded with Qwen3-Embedding-8B and matched to the
               centroids of Section A's 46 tasks (their raw statements, re-embedded with our model).
3. Skills:     each skill topic gets  alpha * direct similarity to the initiative
                                    + (1 - alpha) * task-weighted task-skill affinity.
4. Evidence:   the closest real task statements (USAJobs postings) and skill statements
               (our postings) are returned with every result.

Embeddings of new text come from a disk cache first; the model is only loaded when a GPU is
available and the text isn't cached. That is what makes the demo safe on a laptop.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path | str = ROOT / "config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def _norm(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def _pick(df: pd.DataFrame, preferred, candidates, required=True):
    if preferred and preferred in df.columns:
        return preferred
    for c in candidates:
        if c in df.columns:
            return c
    if required:
        raise KeyError(f"None of {[preferred] + list(candidates)} found in columns {list(df.columns)}")
    return None


def requirement_ids(cfg: dict) -> set:
    """Topics left out of skill answers: the rebuilt hierarchy's requirement branch when
    skills.exclude_requirement_branch is on (and that file has one), otherwise skills.exclude_skill_ids."""
    s = cfg["skills"]
    override = s.get("hierarchy_override_csv")
    if s.get("exclude_requirement_branch") and override and (ROOT / override).exists():
        h = pd.read_csv(ROOT / override)
        if "branch" in h.columns:
            return set(h.loc[h["branch"] == "requirement", "skill_id"].astype(int))
    return set(s.get("exclude_skill_ids", []) or [])


def _key(text: str) -> str:
    return "h" + hashlib.sha256(text.strip().encode()).hexdigest()[:32]


# --------------------------------------------------------------------------- embeddings
class MissingEmbedding(RuntimeError):
    def __init__(self, texts):
        super().__init__(f"{len(texts)} text(s) not in the query cache and no GPU available")
        self.texts = texts


class QueryEmbedder:
    def __init__(self, cfg: dict):
        e = cfg["embedding"]
        self.model_name = e["model_name"]
        self.dtype = e.get("dtype", "float16")
        self.batch_size = e.get("batch_size", 32)
        self.cache_path = ROOT / e["query_cache"]
        self._model = None
        self.cache: dict[str, np.ndarray] = {}
        if self.cache_path.exists():
            with np.load(self.cache_path) as z:
                self.cache = {k: z[k] for k in z.files}

    @staticmethod
    def gpu_available() -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except Exception:
            return False

    def _load(self):
        if self._model is None:
            import torch
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(
                self.model_name, device="cuda",
                model_kwargs={"torch_dtype": getattr(torch, self.dtype)},
            )
        return self._model

    def encode_raw(self, texts: list[str]) -> np.ndarray:
        """Direct model call (GPU). Used for bulk jobs like task statements."""
        m = self._load()
        v = m.encode(texts, batch_size=self.batch_size, normalize_embeddings=True,
                     show_progress_bar=len(texts) > 100, convert_to_numpy=True)
        return v.astype(np.float32)

    def encode(self, texts: list[str], allow_model: bool | None = None) -> np.ndarray:
        missing = [t for t in dict.fromkeys(texts) if _key(t) not in self.cache]
        if missing:
            if allow_model is None:
                allow_model = self.gpu_available()
            if not allow_model:
                raise MissingEmbedding(missing)
            vecs = self.encode_raw(missing)
            for t, v in zip(missing, vecs):
                self.cache[_key(t)] = v
            self.save()
        return _norm(np.stack([self.cache[_key(t)] for t in texts]))

    def has(self, text: str) -> bool:
        return _key(text) in self.cache

    def save(self):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(self.cache_path, **self.cache)


# --------------------------------------------------------------------------- engine
class InitiativeEngine:
    def __init__(self, cfg: dict | None = None, llm=None):
        self.cfg = cfg or load_config()
        self.embedder = QueryEmbedder(self.cfg)
        self._llm = llm
        self.prompt_template = (ROOT / "prompts/decompose_initiative.txt").read_text()
        self._load_skills()
        self._load_tasks()
        # task x skill affinity in the shared Qwen space
        self.task_skill_sem = self.task_vecs @ self.skill_vecs.T
        self.cooc = self._load_cooccurrence()
        self.task_skill = self.affinity(self.cfg["scoring"].get("cooc_weight", 0.0) or 0.0)
        self.skill_skill = self.skill_vecs @ self.skill_vecs.T
        self.weak_task_score, self.weak_source = self._calibrate_weak()
        self.seniority = self._load_seniority()

    # ---------- task-skill affinity ----------
    def _load_cooccurrence(self):
        """Task-skill co-occurrence (src/cooccurrence.py), aligned to this engine's tasks and skills; None if absent."""
        return self._load_cooccurrence_from(
            ROOT / self.cfg["scoring"].get("cooccurrence_npz", "outputs/cooccurrence/task_skill_cooccurrence.npz"))

    def _load_cooccurrence_from(self, path):
        path = Path(path)
        if not path.exists():
            return None
        z = np.load(path, allow_pickle=True)
        t_pos = {t: i for i, t in enumerate(z["task_ids"].tolist())}
        s_pos = {s: j for j, s in enumerate(z["skill_ids"].tolist())}
        ti = [t_pos.get(t) for t in self.tasks["task_id"]]
        sj = [s_pos.get(s) for s in self.skills["topic_id"]]
        if any(i is None for i in ti) or any(j is None for j in sj):
            return None  # built for another task or skill set: ignore rather than misalign
        return z["jaccard"][np.ix_(ti, sj)]

    def affinity(self, cooc_weight: float = 0.0) -> np.ndarray:
        """Task x skill affinity: semantic, optionally blended with co-occurrence.
        Co-occurrence is rescaled to the semantic matrix's own range so the two mix on one scale."""
        sem = self.task_skill_sem
        if not cooc_weight or self.cooc is None:
            return sem
        c = self.cooc / self.cooc.max() if self.cooc.max() > 0 else self.cooc
        c = sem.min() + c * (sem.max() - sem.min())
        return (1 - cooc_weight) * sem + cooc_weight * c

    # ---------- calibration / extras ----------
    def _calibrate_weak(self):
        """Weak-match threshold: fixed in config, or the 5th percentile of top task scores on the gold set
        (every gold initiative is in Section A's coverage by construction)."""
        fixed = self.cfg["scoring"].get("weak_task_score")
        if fixed is not None:
            return float(fixed), "config"
        try:
            gold = pd.read_csv(ROOT / self.cfg["gold_set"]["csv"])
            texts = [t.strip() for t in gold["initiative_name"].astype(str) if self.embedder.has(t)]
            if len(texts) < 10:
                return 0.5, "default"
            top = (self.embedder.encode(texts, allow_model=False) @ self.task_vecs.T).max(1)
            return float(np.quantile(top, 0.05)), f"gold set 5th percentile (n={len(texts)})"
        except Exception:
            return 0.5, "default"

    def _load_seniority(self):
        path = self.cfg.get("seniority", {}).get("model")
        if not path or not (ROOT / path).exists():
            return None
        import joblib
        return joblib.load(ROOT / path)

    def seniority_estimate(self, topic_ids) -> dict | None:
        """Seniority profile of a set of skill topics, from the posting-level model (src/seniority.py)."""
        if self.seniority is None:
            return None
        cols = self.seniority["columns"]
        x = np.array([[1.0 if c in set(topic_ids) else 0.0 for c in cols]])
        p = self.seniority["model"].predict_proba(x)[0]
        return {c: round(float(v), 3) for c, v in zip(self.seniority["classes"], p)}

    # ---------- loading ----------
    def _load_skills(self):
        s = self.cfg["skills"]
        cols = s.get("columns", {}) or {}
        stm = pd.read_csv(ROOT / s["statements_csv"])
        emb = np.load(ROOT / s["embeddings_npy"], mmap_mode="r")
        labels = np.load(ROOT / s["labels_npy"])
        if not (len(stm) == len(emb) == len(labels)):
            raise ValueError(f"Row mismatch: statements {len(stm)}, embeddings {len(emb)}, labels {len(labels)}")

        tax = pd.read_csv(ROOT / s["taxonomy_csv"])
        tid = _pick(tax, cols.get("topic_id"), ["topic_id", "id", "cluster_id", "topic"])
        tname = _pick(tax, cols.get("topic_name"), ["topic_name", "name", "label", "topic_label"])
        tdesc = _pick(tax, cols.get("description"), ["description", "topic_description"], required=False)
        tgroup = _pick(tax, cols.get("group"), ["parent_group", "group", "l2_name"], required=False)
        tdom = _pick(tax, cols.get("domain"), ["top_level_domain", "domain", "l3_name"], required=False)
        tstat = _pick(tax, cols.get("status"), ["status", "quality"], required=False)
        tbranch = _pick(tax, cols.get("branch"), ["branch"], required=False)

        keep = pd.Series(True, index=tax.index)
        if tbranch:
            keep &= tax[tbranch].astype(str).str.lower() == str(s.get("skill_branch_value", "skill")).lower()
        if tstat and s.get("exclude_status"):
            keep &= ~tax[tstat].isin(s["exclude_status"])
        self.excluded_skill_ids = requirement_ids(self.cfg)
        if self.excluded_skill_ids:
            keep &= ~tax[tid].isin(self.excluded_skill_ids)
        tax = tax[keep].copy()

        # optional rebuilt hierarchy (leaves unchanged, only group/domain differ)
        override = s.get("hierarchy_override_csv")
        if override and (ROOT / override).exists():
            h = pd.read_csv(ROOT / override).set_index("skill_id")
            tax[tgroup or "parent_group"] = tax[tid].map(h["parent_group"]).fillna(tax.get(tgroup, ""))
            tax[tdom or "top_level_domain"] = tax[tid].map(h["top_level_domain"]).fillna(tax.get(tdom, ""))
            tgroup, tdom = tgroup or "parent_group", tdom or "top_level_domain"
            self.hierarchy_source = override
        else:
            self.hierarchy_source = s["taxonomy_csv"]

        esco_near = {}
        if s.get("esco_eval_csv") and (ROOT / s["esco_eval_csv"]).exists():
            ev = pd.read_csv(ROOT / s["esco_eval_csv"])
            esco_near = dict(zip(ev["topic"], ev["nearest_esco_skills"].fillna("")))
        low_max = s.get("low_support_max", 5)

        self.skill_text_col = _pick(stm, cols.get("statement_text"),
                                    ["statement", "text", "skill", "skill_statement", "clean_statement"])
        self.skill_post_col = _pick(stm, cols.get("posting_id"), ["job_id", "posting_id"], required=False)

        rows, vecs = [], []
        emb_n = _norm(emb)
        self.skill_members: dict = {}
        for _, r in tax.iterrows():
            idx = np.where(labels == r[tid])[0]
            if len(idx) == 0:
                continue
            vecs.append(_norm(emb_n[idx].mean(0)))
            self.skill_members[r[tid]] = idx
            rows.append({
                "topic_id": r[tid], "skill": r[tname],
                "description": r[tdesc] if tdesc else "",
                "group": r[tgroup] if tgroup else "",
                "domain": r[tdom] if tdom else "",
                "status": r[tstat] if tstat else "",
                "size": len(idx),
                "low_support": len(idx) <= low_max,
                "esco_nearest": esco_near.get(r[tid], ""),
            })
        if not rows:
            raise ValueError("No skill topics matched the labels file — check topic_id column and labels_npy")
        self.skills = pd.DataFrame(rows)
        self.skill_vecs = np.stack(vecs)
        self.skill_stm = stm
        self.skill_sources = {}  # statement -> an example source posting (src/verify_grounding.py)
        grounding = ROOT / "outputs/eval/grounding_skills.csv"
        if grounding.exists():
            g = pd.read_csv(grounding)
            for r in g[g["n_postings"] > 0].itertuples():
                src = {"posting_title": r.posting_title, "agency": r.agency, "posting_id": str(r.job_id),
                       "n_postings": int(r.n_postings), "grounded": bool(r.grounded)}
                if isinstance(getattr(r, "quote", None), str):
                    src["quote"] = r.quote
                self.skill_sources[" ".join(str(r.statement).lower().split())] = src
        self.skill_emb = emb_n

    def _load_tasks(self):
        t = self.cfg["tasks"]
        tax = pd.read_csv(ROOT / t["taxonomy_csv"])
        tax = tax[~tax["task_id"].isin(t.get("exclude_task_ids", []))]
        stm = pd.read_csv(ROOT / t["statements_csv"])
        emb_path = ROOT / t["embeddings_npy"]
        if not emb_path.exists():
            raise FileNotFoundError(f"{emb_path} missing — run `python src/embed_section_a_tasks.py` (or `python src/precompute.py --embed`) on a GPU node")
        emb = _norm(np.load(emb_path))
        if len(emb) != len(stm):
            raise ValueError(f"Task embeddings ({len(emb)}) don't match task statements ({len(stm)})")

        rows, vecs = [], []
        self.task_members: dict = {}
        for _, r in tax.iterrows():
            idx = np.where(stm["task_id"].values == r["task_id"])[0]
            if len(idx) == 0:
                continue
            vecs.append(_norm(emb[idx].mean(0)))
            self.task_members[r["task_id"]] = idx
            rows.append({"task_id": r["task_id"], "task": r["name"], "description": r.get("description", ""),
                         "group": r.get("l2_name", ""), "area": r.get("l3_name", ""),
                         "status": r.get("status", ""), "size": len(idx)})
        self.tasks = pd.DataFrame(rows)
        self.task_vecs = np.stack(vecs)
        grounding = ROOT / "outputs/eval/grounding_tasks.csv"  # src/verify_grounding.py
        if "statement_id" in stm.columns and grounding.exists():
            g = pd.read_csv(grounding)
            ok = dict(zip(g["statement_id"], g["status"].isin(["exact", "normalized"])))
            stm = stm.assign(grounded=stm["statement_id"].map(ok))
        self.task_stm = stm
        self.task_emb = emb

    # ---------- steps ----------
    @property
    def llm(self):
        if self._llm is None:
            from llm import LLM  # src/ is on sys.path when run from src or the app
            self._llm = LLM(self.cfg["llm"])
        return self._llm

    def decompose(self, initiative: str, use_llm: bool = True) -> list[str]:
        if not use_llm:
            return []
        prompt = self.prompt_template.format(initiative=initiative.strip())
        out = self.llm.complete_json(prompt, tag="sprint6_decompose")
        phrases = [p.strip() for p in out.get("tasks", []) if isinstance(p, str) and p.strip()]
        return phrases[:6]

    def run(self, initiative: str, use_llm: bool = True, phrases: list[str] | None = None,
            top_tasks: int | None = None, top_skills: int | None = None, alpha: float | None = None,
            allow_model: bool | None = None, n_evidence: int = 3, dedupe: bool | None = None,
            cooc_weight: float | None = None) -> dict:
        sc = self.cfg["scoring"]
        ts_aff = self.task_skill if cooc_weight is None else self.affinity(cooc_weight)
        top_tasks = top_tasks or sc["top_tasks"]
        top_skills = top_skills or sc["top_skills"]
        alpha = sc["alpha"] if alpha is None else alpha

        if phrases is None:
            try:
                phrases = self.decompose(initiative, use_llm)
            except Exception as e:  # LLM down or no key: degrade to initiative-only, never crash the demo
                phrases, llm_error = [], str(e)
            else:
                llm_error = None
        else:
            llm_error = None

        texts = [initiative.strip()] + phrases
        Q = self.embedder.encode(texts, allow_model=allow_model)
        q0 = Q[0]

        # tasks: half the initiative itself, half the best-matching phrase
        ts = Q @ self.task_vecs.T
        task_score = ts[0] if len(Q) == 1 else 0.5 * ts[0] + 0.5 * ts[1:].max(0)
        t_idx = np.argsort(-task_score)[:top_tasks]

        # skills: direct + via the matched tasks
        ss = Q @ self.skill_vecs.T
        direct = ss[0] if len(Q) == 1 else 0.5 * ss[0] + 0.5 * ss[1:].max(0)
        w = np.clip(task_score[t_idx] - sc.get("task_weight_floor", 0.0), 1e-6, None)
        via = (w[:, None] * ts_aff[t_idx]).sum(0) / w.sum()
        skill_score = alpha * direct + (1 - alpha) * via
        s_idx, hidden = self._select_skills(skill_score, top_skills, dedupe)

        tasks = self.tasks.iloc[t_idx].copy()
        tasks["score"] = task_score[t_idx]
        tasks["evidence"] = [self._task_evidence(tid, q0, n_evidence) for tid in tasks["task_id"]]

        skills = self.skills.iloc[s_idx].copy()
        skills["score"] = skill_score[s_idx]
        skills["direct"] = direct[s_idx]
        skills["via_tasks"] = via[s_idx]
        best_task = ts_aff[t_idx][:, s_idx].argmax(0)
        skills["linked_task"] = self.tasks.iloc[t_idx]["task"].to_numpy(dtype=object)[best_task]
        skills["evidence"] = [self._skill_evidence(tid, q0, n_evidence) for tid in skills["topic_id"]]

        top_task = float(task_score[t_idx[0]])
        return {"initiative": initiative, "phrases": phrases, "llm_error": llm_error,
                "tasks": tasks.reset_index(drop=True), "skills": skills.reset_index(drop=True),
                "weak_match": top_task < self.weak_task_score, "top_task_score": top_task,
                "weak_threshold": self.weak_task_score, "hidden_duplicates": hidden,
                "seniority": self.seniority_estimate(skills["topic_id"].tolist())}

    def _select_skills(self, score, k, dedupe=None):
        """Top-k skills, skipping near-duplicates of a higher-ranked pick (centroid cosine >= threshold)."""
        th = self.cfg["scoring"].get("dedupe_threshold")
        if dedupe is False or th is None:
            return np.argsort(-score)[:k], []
        chosen, hidden = [], []
        for j in np.argsort(-score):
            dup = next((c for c in chosen if self.skill_skill[j, c] >= th), None)
            if dup is None:
                chosen.append(j)
            else:
                hidden.append((self.skills.skill.iloc[j], self.skills.skill.iloc[dup]))
            if len(chosen) == k:
                break
        return np.array(chosen), hidden

    def _task_evidence(self, task_id, q, n):
        idx = self.task_members[task_id]
        order = idx[np.argsort(-(self.task_emb[idx] @ q))[:n]]
        cols = [c for c in ["text", "evidence", "posting_title", "agency", "job_family", "posting_id", "statement_id",
                            "grounded"] if c in self.task_stm.columns]
        recs = self.task_stm.iloc[order][cols].rename(columns={"evidence": "quote"}).to_dict("records")
        for r in recs:  # NaN (no grounding check run) -> None
            if "grounded" in r and r["grounded"] != r["grounded"]:
                r["grounded"] = None
        return recs

    def _skill_evidence(self, topic_id, q, n):
        idx = self.skill_members[topic_id]
        order = idx[np.argsort(-(self.skill_emb[idx] @ q))[:n]]
        cols = [self.skill_text_col] + ([self.skill_post_col] if self.skill_post_col else [])
        recs = self.skill_stm.iloc[order][cols].rename(columns={self.skill_text_col: "text"}).to_dict("records")
        for r in recs:
            src = self.skill_sources.get(" ".join(str(r["text"]).lower().split()))
            if src:
                r.update({k: v for k, v in src.items() if k not in r})
        return recs

    def task_skill_table(self) -> pd.DataFrame:
        """Long-form task-skill map (data-contract table): top 10 skills per task with score and evidence."""
        rows = []
        w = self.cfg["scoring"].get("cooc_weight", 0.0) or 0.0
        for i, t in self.tasks.iterrows():
            for j in np.argsort(-self.task_skill[i])[:10]:
                row = {"task_id": t.task_id, "task": t.task, "skill_topic_id": self.skills.topic_id.iloc[j],
                       "skill": self.skills.skill.iloc[j], "score": float(self.task_skill[i, j]),
                       "semantic": float(self.task_skill_sem[i, j])}
                if self.cooc is not None:
                    row["cooccurrence_jaccard"] = float(self.cooc[i, j])
                row["evidence"] = ("semantic: cosine of Qwen3-8B centroids" if not w or self.cooc is None else
                                   f"{1 - w:.2f} x semantic + {w:.2f} x co-occurrence in shared postings")
                rows.append(row)
        return pd.DataFrame(rows)

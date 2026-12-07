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
        self.task_skill = self.task_vecs @ self.skill_vecs.T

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
        if s.get("exclude_skill_ids"):
            keep &= ~tax[tid].isin(s["exclude_skill_ids"])
        tax = tax[keep].copy()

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
            })
        if not rows:
            raise ValueError("No skill topics matched the labels file — check topic_id column and labels_npy")
        self.skills = pd.DataFrame(rows)
        self.skill_vecs = np.stack(vecs)
        self.skill_stm = stm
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
            allow_model: bool | None = None, n_evidence: int = 3) -> dict:
        sc = self.cfg["scoring"]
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
        via = (w[:, None] * self.task_skill[t_idx]).sum(0) / w.sum()
        skill_score = alpha * direct + (1 - alpha) * via
        s_idx = np.argsort(-skill_score)[:top_skills]

        tasks = self.tasks.iloc[t_idx].copy()
        tasks["score"] = task_score[t_idx]
        tasks["evidence"] = [self._task_evidence(tid, q0, n_evidence) for tid in tasks["task_id"]]

        skills = self.skills.iloc[s_idx].copy()
        skills["score"] = skill_score[s_idx]
        skills["direct"] = direct[s_idx]
        skills["via_tasks"] = via[s_idx]
        best_task = self.task_skill[t_idx][:, s_idx].argmax(0)
        skills["linked_task"] = self.tasks.iloc[t_idx]["task"].values[best_task]
        skills["evidence"] = [self._skill_evidence(tid, q0, n_evidence) for tid in skills["topic_id"]]

        return {"initiative": initiative, "phrases": phrases, "llm_error": llm_error,
                "tasks": tasks.reset_index(drop=True), "skills": skills.reset_index(drop=True)}

    def _task_evidence(self, task_id, q, n):
        idx = self.task_members[task_id]
        order = idx[np.argsort(-(self.task_emb[idx] @ q))[:n]]
        cols = [c for c in ["text", "posting_title", "agency", "job_family", "posting_id"] if c in self.task_stm.columns]
        return self.task_stm.iloc[order][cols].to_dict("records")

    def _skill_evidence(self, topic_id, q, n):
        idx = self.skill_members[topic_id]
        order = idx[np.argsort(-(self.skill_emb[idx] @ q))[:n]]
        cols = [self.skill_text_col] + ([self.skill_post_col] if self.skill_post_col else [])
        return self.skill_stm.iloc[order][cols].rename(columns={self.skill_text_col: "text"}).to_dict("records")

    def task_skill_table(self) -> pd.DataFrame:
        """Long-form task-skill map (data-contract table): every pair with score and evidence type."""
        rows = []
        for i, t in self.tasks.iterrows():
            for j in np.argsort(-self.task_skill[i])[:10]:
                rows.append({"task_id": t.task_id, "task": t.task, "skill_topic_id": self.skills.topic_id.iloc[j],
                             "skill": self.skills.skill.iloc[j], "score": float(self.task_skill[i, j]),
                             "evidence": "semantic: cosine of Qwen3-8B centroids"})
        return pd.DataFrame(rows)

"""Phases 2 to 5 of the same-corpus task taxonomy: embed, sweep k, cluster, name, build the hierarchy, export.

Input: data/extracted/task_statements_own.csv from src/task_extraction.py (only verdict == duty is used).
Same models and methods as the skill side: Qwen3-Embedding-8B, k-means with a silhouette + stability sweep,
Claude Opus 5.5 naming with good / vague / mixed / noise ratings, an LLM-proposed hierarchy.

    python src/task_taxonomy.py embed                 # GPU (Explorer): Qwen3-Embedding-8B, 4096-dim
    python src/task_taxonomy.py sweep                 # CPU is fine: k = 20..200, silhouette, size, stability (ARI)
    python src/task_taxonomy.py cluster [--k K]       # final labels; default k = the sweep's recommendation
    python src/task_taxonomy.py use-leiden            # optional: build on Leiden (after compare_clustering.py)
    python src/task_taxonomy.py name                  # LLM names and rates every topic (cached, parallel)
    python src/task_taxonomy.py hierarchy             # single-pass LLM hierarchy + a human check sheet
    python src/task_taxonomy.py export                # files in the Section A schema, so the engine can switch

Selection rule for k, fixed before the sweep: among k with fewer than 10% of clusters under 10 statements
and mean pairwise ARI >= 0.5 across three seeds, take the highest silhouette.

Writes (outputs/own_tasks/ unless noted)
  data/processed/own_task_meta.csv, own_task_embeddings.npy    statements in embedding order
  k_sweep_results.csv, data/processed/own_task_labels_k{k}.npy
  task_topics.csv                     topic_id, name, description, quality_rating, status, size, ...
  task_hierarchy.csv                  leaf -> group -> domain, with descriptions
  outputs/review/task_hierarchy_check.csv   15-minute human check: fill "flag" for clearly wrong placements
  data/own_tasks/task_taxonomy.csv, task_statements.csv   engine inputs (tasks.taxonomy_csv / statements_csv)
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from initiative_engine import load_config  # noqa: E402
from hierarchy_review import review  # noqa: E402
from llm import LLM  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATEMENTS = ROOT / "data/extracted/task_statements_own.csv"
META = ROOT / "data/processed/own_task_meta.csv"
EMB = ROOT / "data/processed/own_task_embeddings.npy"
LABELS = ROOT / "data/processed/own_task_labels_k{k}.npy"
OUT = ROOT / "outputs/own_tasks"
SWEEP = OUT / "k_sweep_results.csv"
CHOSEN = OUT / "chosen_k.json"
TOPICS = OUT / "task_topics.csv"
HIER = OUT / "task_hierarchy.csv"
HIER_CHECK = ROOT / "outputs/review/task_hierarchy_check.csv"
NAMES_CHECK = ROOT / "outputs/review/task_topic_names_check.csv"
EXPORT = ROOT / "data/own_tasks"

MODEL = "claude-opus-5-5"
REVIEWER = "claude-fable-5-2"  # a different model reviews the proposed hierarchy
ARCHIVE = ROOT / "outputs/archive"
NO_PRIOR = "There is no earlier version of this hierarchy; choose new group and domain names."
K_RANGE = list(range(20, 201, 10))
SEEDS = [1, 2, 3]
TINY = 10
MAX_FRAGMENTED, MIN_ARI = 10.0, 0.5
N_KEYWORDS, N_CENTRAL, N_RANDOM = 15, 15, 10
STATUS = {"good": "keep", "vague": "low_specificity", "mixed": "mixed_unresolved", "noise": "noise"}


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def tid(c: int) -> str:
    return f"OT{c:03d}"


def chosen_k(arg_k=None) -> int:
    if arg_k:
        return int(arg_k)
    if CHOSEN.exists():
        return int(json.loads(CHOSEN.read_text())["k"])
    sys.exit("No k chosen yet: run `sweep` (or pass --k).")


def labels_path(k: int) -> Path:
    """The partition the taxonomy is built on: k-means by default, Leiden after `use-leiden`."""
    method = json.loads(CHOSEN.read_text()).get("method", "k-means") if CHOSEN.exists() else "k-means"
    if method == "Leiden":
        return ROOT / f"data/processed/own_task_labels_leiden_k{k}.npy"
    return Path(str(LABELS).format(k=k))


def use_leiden(k=None):
    """Build the taxonomy on the Leiden partition (src/compare_clustering.py --side task) instead of k-means."""
    k = chosen_k(k)
    path = ROOT / f"data/processed/own_task_labels_leiden_k{k}.npy"
    if not path.exists():
        sys.exit(f"{path} missing: run `python src/compare_clustering.py --side task` first.")
    lab = np.load(path)
    _, lab = np.unique(lab, return_inverse=True)  # topic numbers 0..n-1, like k-means
    np.save(path, lab)
    CHOSEN.write_text(json.dumps({**json.loads(CHOSEN.read_text()), "method": "Leiden"}))
    print(f"The taxonomy will be built on the Leiden partition ({len(set(lab))} topics): re-run name, hierarchy, export.")


def make_llm(model: str) -> LLM:
    return LLM({**load_config().get("llm", {}), "provider": "anthropic", "model": model, "max_tokens": 16000})


# ---------------------------------------------------------------- phase 2
def embed():
    import torch
    from sentence_transformers import SentenceTransformer

    if not torch.cuda.is_available():
        sys.exit("No GPU visible: run `embed` on an Explorer GPU node.")
    df = pd.read_csv(STATEMENTS)
    df = df[df["verdict"] == "duty"].reset_index(drop=True)
    print(f"{len(df):,} duty statements from {df['posting_id'].nunique()} postings")
    model = SentenceTransformer(load_config()["embedding"].get("model_name", "Qwen/Qwen3-Embedding-8B"),
                                model_kwargs={"torch_dtype": torch.float16})
    vecs = model.encode(df["task_text"].tolist(), batch_size=32, show_progress_bar=True)
    META.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(META, index=False)
    np.save(EMB, vecs.astype(np.float16))  # float16 keeps the file under GitHub's 100 MB limit
    print(f"Saved {vecs.shape} -> {EMB}")


# ---------------------------------------------------------------- phase 3
def sweep(k_values=None):
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score, silhouette_score

    X = unit(np.load(EMB))
    ks = [k for k in (k_values or K_RANGE) if k <= len(X) // 5]
    print(f"Sweeping k over {ks} on {X.shape}")
    rows = []
    for k in ks:
        labels = KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(X)
        np.save(str(LABELS).format(k=k), labels)
        sil = silhouette_score(X, labels, metric="cosine", sample_size=min(5000, len(X)), random_state=42)
        others = [KMeans(n_clusters=k, random_state=s, n_init=3).fit_predict(X) for s in SEEDS]
        aris = [adjusted_rand_score(a, b) for a, b in combinations([labels] + others, 2)]
        sizes = pd.Series(labels).value_counts()
        rows.append({"k": k, "silhouette": round(float(sil), 4), "mean_ari": round(float(np.mean(aris)), 4),
                     "min_size": int(sizes.min()), "median_size": float(sizes.median()), "max_size": int(sizes.max()),
                     "clusters_under_10": int((sizes < TINY).sum()),
                     "pct_fragmented": round(100 * (sizes < TINY).sum() / k, 1)})
        print(f"k={k:3d}  silhouette {rows[-1]['silhouette']:.4f}  ARI {rows[-1]['mean_ari']:.3f}  "
              f"fragmented {rows[-1]['pct_fragmented']:4.1f}%  sizes {rows[-1]['min_size']}-{rows[-1]['max_size']}")
    res = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(SWEEP, index=False)
    ok = res[(res["pct_fragmented"] < MAX_FRAGMENTED) & (res["mean_ari"] >= MIN_ARI)]
    pick = (ok if len(ok) else res).sort_values("silhouette", ascending=False).iloc[0]
    CHOSEN.write_text(json.dumps({"k": int(pick["k"]), "rule_met": bool(len(ok)),
                                  "silhouette": float(pick["silhouette"]), "mean_ari": float(pick["mean_ari"])}))
    print(f"\nRecommended k = {int(pick['k'])} (silhouette {pick['silhouette']:.4f}, ARI {pick['mean_ari']:.3f}, "
          f"{pick['pct_fragmented']}% fragmented)" + ("" if len(ok) else "  [no k met the rule: best silhouette]"))
    print(f"Saved {SWEEP} and {CHOSEN}")


def cluster(k=None):
    k = chosen_k(k)
    path = Path(str(LABELS).format(k=k))
    if not path.exists():
        from sklearn.cluster import KMeans
        np.save(path, KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(unit(np.load(EMB))))
    CHOSEN.write_text(json.dumps({**(json.loads(CHOSEN.read_text()) if CHOSEN.exists() else {}), "k": k}))
    sizes = pd.Series(np.load(path)).value_counts()
    print(f"k = {k}: {len(sizes)} topics, sizes {sizes.min()}-{sizes.max()} (median {sizes.median():.0f}) -> {path}")


# ---------------------------------------------------------------- phase 4
def top_keywords(texts, labels):
    from sklearn.feature_extraction.text import CountVectorizer

    ids = np.unique(labels)
    vec = CountVectorizer(ngram_range=(1, 2), stop_words="english")
    counts = vec.fit_transform([" ".join(texts[labels == c]) for c in ids]).toarray().astype(float)
    tf = counts / counts.sum(axis=1, keepdims=True).clip(min=1)
    scores = tf * np.log(1 + counts.sum() / counts.sum(axis=0).clip(min=1))
    terms = vec.get_feature_names_out()
    return {c: [terms[i] for i in scores[r].argsort()[::-1][:N_KEYWORDS]] for r, c in enumerate(ids)}


def cluster_text(c, texts, labels, X, keywords, rng):
    idx = np.where(labels == c)[0]
    order = np.argsort(-(X[idx] @ unit(X[idx].mean(0))))
    central, rest = idx[order[:N_CENTRAL]], idx[order[N_CENTRAL:]]
    rand = rng.choice(rest, min(N_RANDOM, len(rest)), replace=False) if len(rest) else []
    return (f"Cluster {c} ({len(idx)} statements)\n\nTop keywords: {', '.join(keywords[c])}\n\n"
            "Most typical statements:\n" + "\n".join(f"- {texts[i]}" for i in central) + "\n\n"
            "Random other members:\n" + "\n".join(f"- {texts[i]}" for i in rand))


def name(k=None, model=MODEL, workers=8):
    k = chosen_k(k)
    meta, X = pd.read_csv(META), unit(np.load(EMB))
    labels = np.load(labels_path(k))
    texts = meta["task_text"].to_numpy()
    keywords = top_keywords(texts, labels)
    rng = np.random.default_rng(42)
    template = (ROOT / "prompts/task_topic_naming.txt").read_text(encoding="utf-8")
    prompts = {c: template.format(cluster=cluster_text(c, texts, labels, X, keywords, rng)) for c in np.unique(labels)}
    llm = make_llm(model)

    def one(c):
        out = llm.complete_json(prompts[c], tag="task_topic_naming")
        return c, out if isinstance(out, dict) else {}

    rows = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in as_completed([pool.submit(one, c) for c in prompts]):
            try:
                c, o = fut.result()
            except Exception as e:  # cached answers survive; re-run to retry the failures
                print(f"FAILED: {str(e)[:150]}")
                continue
            q = str(o.get("quality", "")).lower()
            q = q if q in STATUS else "mixed"
            idx = labels == c
            fam = meta.loc[idx, "job_family"].fillna("").value_counts()
            rows.append({"topic_id": tid(int(c)), "cluster": int(c), "name": str(o.get("name", "")).strip(),
                         "description": str(o.get("description", "")).strip(), "quality_rating": q,
                         "status": STATUS[q], "reason": str(o.get("reason", "")).strip(), "size": int(idx.sum()),
                         "postings": int(meta.loc[idx, "posting_id"].nunique()),
                         "job_families": "; ".join(f"{f} ({n})" for f, n in fam.head(3).items() if f),
                         "keywords": ", ".join(keywords[c])})
            print(f"[{len(rows)}/{len(prompts)}] {tid(int(c))} {rows[-1]['name']} ({q})")
    if not rows:
        sys.exit("Every naming call failed (see the FAILED lines above); nothing was written. Fix the cause "
                 "(often: ANTHROPIC_API_KEY not set in this shell) and run `name` again.")
    topics = pd.DataFrame(rows).sort_values("cluster")
    OUT.mkdir(parents=True, exist_ok=True)
    topics.to_csv(TOPICS, index=False)
    ex = {}
    for c in topics["cluster"]:
        idx = np.where(labels == c)[0]
        ex[c] = " | ".join(texts[idx[np.argsort(-(X[idx] @ unit(X[idx].mean(0))))[:3]]])
    sheet = topics[["topic_id", "name", "quality_rating", "size", "job_families", "reason"]].copy()
    sheet.insert(4, "examples", topics["cluster"].map(ex))
    sheet["human_ok"], sheet["better_name"], sheet["human_note"] = "", "", ""
    NAMES_CHECK.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(NAMES_CHECK, index=False)
    print(f"Human check of names and ratings: {NAMES_CHECK}")
    print(f"\nSaved {len(topics)} topics -> {TOPICS}\n" + topics["quality_rating"].value_counts().to_string())
    if len(topics) < len(prompts):
        print(f"{len(prompts) - len(topics)} topics failed: run `name` again (finished ones are cached)")


# ---------------------------------------------------------------- phase 5
def centroids(meta, X, labels):
    return {tid(int(c)): unit(X[labels == c].mean(0)) for c in np.unique(labels)}


def prior_names(prior: Path | None) -> str:
    """Earlier group and domain names, offered for reuse where they still fit."""
    if prior is None or not Path(prior).exists():
        return NO_PRIOR
    old = pd.read_csv(prior)
    lines = [f"- {d}: {', '.join(sorted(g['l2_name'].unique()))}" for d, g in old.groupby("l3_name")]
    return ("An earlier version of this taxonomy used the domains and groups below. Reuse a name when the group "
            "you form covers the same work; create a new name only where these leaves genuinely do not fit the "
            "earlier structure.\n" + "\n".join(lines))


def latest_archive_hierarchy() -> Path | None:
    found = sorted(ARCHIVE.glob("own_tasks_*/task_hierarchy.csv"), key=lambda p: p.stat().st_mtime)
    return found[-1] if found else None


def archive(name: str):
    """Copy the current taxonomy (outputs and engine inputs) to outputs/archive/own_tasks_<name>/ before a rebuild."""
    import shutil
    dest = ARCHIVE / f"own_tasks_{name}"
    dest.mkdir(parents=True, exist_ok=True)
    for f in list(OUT.glob("*.csv")) + list(OUT.glob("*.json")) + list(EXPORT.glob("*.csv")) + [HIER_CHECK]:
        if f.exists():
            shutil.copy2(f, dest / (f"engine_{f.name}" if f.parent == EXPORT else f.name))
    k = chosen_k() if CHOSEN.exists() else None
    if k:
        lab = labels_path(k)
        if lab.exists():
            shutil.copy2(lab, dest / "labels.npy")
    print(f"Archived the current task taxonomy to {dest}")


def hierarchy(model=MODEL, reviewer=REVIEWER, prior=None):
    k = chosen_k()
    topics = pd.read_csv(TOPICS)
    lab = np.load(labels_path(k))
    if set(topics["cluster"]) != set(np.unique(lab).tolist()):
        sys.exit(f"{TOPICS} names {len(topics)} topics but the current partition has {len(np.unique(lab))}: "
                 "run `name` first (it was probably made for an earlier partition).")
    leaves = topics[topics["status"] != "noise"].copy()
    meta, X = pd.read_csv(META), unit(np.load(EMB))
    cent = centroids(meta, X, lab)
    table = "\n".join(f"{r.cluster} | {r.name} | {str(r.description)[:160]} | {r.quality_rating} | {r.size} | "
                      f"{r.job_families}" for r in leaves.itertuples())
    g = max(6, round(len(leaves) / 4))
    prior = prior or latest_archive_hierarchy()
    prompt = (ROOT / "prompts/task_hierarchy.txt").read_text(encoding="utf-8").format(
        n_leaves=len(leaves), leaves=table, n_domains="6 to 8", n_groups=f"{max(4, g - 4)} to {g + 4}",
        prior_names=prior_names(prior))
    out = make_llm(model).complete_json(prompt, tag="task_hierarchy")

    by_cluster = leaves.set_index("cluster")
    rows, placed = [], set()
    for d_i, d in enumerate(out.get("domains", []), 1):
        for g_i, grp in enumerate(d.get("groups", []), 1):
            for leaf in grp.get("leaf_ids", []):
                try:
                    leaf = int(leaf)
                except (TypeError, ValueError):
                    continue
                if leaf in by_cluster.index and leaf not in placed:
                    placed.add(leaf)
                    rows.append({"cluster": leaf, "l2_id": f"G{d_i}.{g_i}", "l2_name": grp.get("name", ""),
                                 "l2_description": grp.get("description", ""), "l3_id": f"D{d_i}",
                                 "l3_name": d.get("name", ""), "l3_description": d.get("description", ""),
                                 "placed_by": "llm"})
    h = pd.DataFrame(rows)
    if h.empty:
        sys.exit("The model returned no usable hierarchy; re-run with another --model.")
    gcent = {gid: unit(np.mean([cent[tid(c)] for c in grp["cluster"]], 0)) for gid, grp in h.groupby("l2_id")}
    for leaf in sorted(set(by_cluster.index) - placed):  # repair: a leaf the model left out joins its nearest group
        best = max(gcent, key=lambda gid: float(cent[tid(leaf)] @ gcent[gid]))
        ref = h[h["l2_id"] == best].iloc[0].to_dict()
        h = pd.concat([h, pd.DataFrame([{**ref, "cluster": leaf, "placed_by": "nearest group (model left it out)"}])])

    h = h.merge(leaves[["cluster", "topic_id", "name", "description", "quality_rating", "size"]], on="cluster")
    verdicts = renames = pd.DataFrame()
    if reviewer:
        h, verdicts, renames = review(make_llm(reviewer), h, "work tasks", "work", leaf_col="cluster")
        print(f"Review by {reviewer}: {len(h.attrs['moves'])} leaves moved, "
              f"{(verdicts['verdict'] == 'mixed').sum() if len(verdicts) else 0} of {h['l2_name'].nunique()} groups "
              f"called mixed, {len(renames)} renames suggested")
        verdicts.to_csv(OUT / "task_hierarchy_review.csv", index=False)
        renames.to_csv(OUT / "task_hierarchy_renames.csv", index=False)
    h = h.sort_values(["l3_id", "l2_id", "cluster"]).reset_index(drop=True)
    h["group_size"] = h.groupby("l2_id")["cluster"].transform("size")
    gcent = {gid: unit(np.mean([cent[t] for t in grp["topic_id"]], 0)) for gid, grp in h.groupby("l2_id")}
    sims = [(float(cent[r.topic_id] @ gcent[r.l2_id]),
             max(((float(cent[r.topic_id] @ v), gid) for gid, v in gcent.items() if gid != r.l2_id), default=(0, "")))
            for r in h.itertuples()]
    h["sim_own_group"] = [round(s, 3) for s, _ in sims]
    h["nearest_other_group"] = [h.loc[h["l2_id"] == o[1], "l2_name"].iloc[0] if o[1] else "" for _, o in sims]
    h["sim_nearest_other"] = [round(o[0], 3) for _, o in sims]
    cols = ["topic_id", "name", "description", "quality_rating", "size", "l2_id", "l2_name", "l2_description",
            "l3_id", "l3_name", "l3_description", "group_size", "sim_own_group", "nearest_other_group",
            "sim_nearest_other", "placed_by"]
    h[cols].to_csv(HIER, index=False)

    check = h[["l3_name", "l2_name", "topic_id", "name", "sim_own_group", "nearest_other_group",
               "sim_nearest_other", "placed_by"]].copy()
    check["closer_to_other_group"] = h["sim_nearest_other"] > h["sim_own_group"]
    if len(verdicts):
        v = verdicts.drop_duplicates("group").set_index("group")
        check["review_group_verdict"] = check["l2_name"].map(v["verdict"]).fillna("")
        check["review_group_note"] = check["l2_name"].map(v["note"]).fillna("")
    if len(renames):
        r = renames[renames["level"] == "group"].drop_duplicates("old").set_index("old")
        check["suggested_group_name"] = check["l2_name"].map(r["new"]).fillna("")
    check["flag"] = ""
    check["move_to_group"] = ""
    HIER_CHECK.parent.mkdir(parents=True, exist_ok=True)
    check.to_csv(HIER_CHECK, index=False)
    print(f"{h['l3_id'].nunique()} domains, {h['l2_id'].nunique()} groups, {len(h)} leaves "
          f"({(h['placed_by'] != 'llm').sum()} placed by repair, {(h['group_size'] == 1).sum()} in single-leaf groups, "
          f"{int(check['closer_to_other_group'].sum())} closer to another group's centroid)")
    print(f"Saved {HIER}\nHuman check: {HIER_CHECK} (fill 'flag' and 'move_to_group' only where clearly wrong)")


def apply_check():
    """Apply the human check: move_to_group moves a topic to that group (by its current name), better_name in
    the names sheet renames a topic, and new_group_name (optional column) renames the row's group."""
    h, chk = pd.read_csv(HIER), pd.read_csv(HIER_CHECK, dtype=str).fillna("")
    groups = h.drop_duplicates("l2_name").set_index("l2_name", drop=False)
    moved = 0
    for r in chk[chk["move_to_group"].astype(str).str.strip() != ""].itertuples():
        target = str(r.move_to_group).strip()
        if target not in groups.index:
            print(f"  {r.topic_id}: unknown group '{target}', skipped")
            continue
        g = groups.loc[target]
        mask = h["topic_id"] == r.topic_id
        for c in ["l2_id", "l2_name", "l2_description", "l3_id", "l3_name", "l3_description"]:
            h.loc[mask, c] = g[c]
        h.loc[mask, "placed_by"] = "human check"
        moved += 1
    names = pd.read_csv(NAMES_CHECK, dtype=str).fillna("") if NAMES_CHECK.exists() else pd.DataFrame()
    renamed = 0
    for r in (names[names["better_name"].str.strip() != ""].itertuples() if len(names) else []):
        h.loc[h["topic_id"] == r.topic_id, "name"] = r.better_name.strip()
        renamed += 1
    if renamed:  # keep the topics table (read by the O*NET/ESCO reports and the export) in step with the renames
        tp = pd.read_csv(TOPICS, dtype={"topic_id": str})
        new = {str(r.topic_id): r.better_name.strip() for r in names[names["better_name"].str.strip() != ""].itertuples()}
        tp["name"] = [new.get(str(i), n) for i, n in zip(tp["topic_id"], tp["name"])]
        tp.to_csv(TOPICS, index=False)
    group_renames = 0
    if "new_group_name" in chk.columns:
        todo = chk[chk["new_group_name"].astype(str).str.strip() != ""].drop_duplicates("l2_name")
        for old, new in zip(todo["l2_name"], todo["new_group_name"]):
            h.loc[h["l2_name"] == old, "l2_name"] = str(new).strip()
            group_renames += 1
    h["group_size"] = h.groupby("l2_id")["topic_id"].transform("size")
    h.to_csv(HIER, index=False)
    print(f"Applied {moved} moves, {renamed} topic renames and {group_renames} group renames -> {HIER}")


# ---------------------------------------------------------------- engine inputs
def export():
    k = chosen_k()
    meta, X = pd.read_csv(META), unit(np.load(EMB))
    labels = np.load(labels_path(k))
    topics, h = pd.read_csv(TOPICS), pd.read_csv(HIER)
    stm = pd.DataFrame({"task_id": [tid(int(c)) for c in labels], "statement_id": meta["statement_id"],
                        "text": meta["task_text"], "posting_id": meta["posting_id"].astype(str),
                        "posting_title": meta["title"], "agency": meta["company_name"],
                        "job_family": meta["job_family"], "evidence": meta["evidence"],
                        "evidence_span": meta["evidence_span"]})
    cent = centroids(meta, X, labels)
    sim = np.array([float(X[i] @ cent[t]) for i, t in enumerate(stm["task_id"])])
    cut = stm.assign(sim=sim).groupby("task_id")["sim"].transform(lambda s: s.quantile(0.25))
    stm.insert(3, "membership", np.where(sim >= cut, "core", "peripheral"))

    tax = h.merge(topics[["topic_id", "status", "postings", "job_families"]], on="topic_id", how="left")
    ex = {t: stm.loc[stm["task_id"] == t].assign(s=sim[stm["task_id"] == t]).nlargest(3, "s")["text"].tolist()
          for t in tax["topic_id"]}
    tax = pd.DataFrame({"task_id": tax["topic_id"], "name": tax["name"], "description": tax["description"],
                        "status": tax["status"], "size": tax["size"], "postings": tax["postings"],
                        "l2_id": tax["l2_id"], "l2_name": tax["l2_name"], "l3_id": tax["l3_id"],
                        "l3_name": tax["l3_name"], "job_families": tax["job_families"],
                        **{f"example_{i}": [(ex[t] + ["", "", ""])[i - 1] for t in tax["topic_id"]] for i in (1, 2, 3)}})
    EXPORT.mkdir(parents=True, exist_ok=True)
    tax.to_csv(EXPORT / "task_taxonomy.csv", index=False)
    stm.to_csv(EXPORT / "task_statements.csv", index=False)
    print(f"Exported {len(tax)} task topics (noise topics left out) and {len(stm):,} statements -> {EXPORT}")
    print("To switch the engine, set in config.yaml under tasks:\n"
          "  taxonomy_csv: data/own_tasks/task_taxonomy.csv\n"
          "  statements_csv: data/own_tasks/task_statements.csv\n"
          "  embeddings_npy: data/processed/own_task_embeddings.npy\n"
          "  exclude_task_ids: []")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["embed", "sweep", "cluster", "use-leiden", "archive", "name", "hierarchy", "apply-check", "export"])
    ap.add_argument("--k", type=int)
    ap.add_argument("--ks", type=int, nargs="*", help="k values for the sweep (default 20..200 by 10)")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--reviewer", default=REVIEWER, help="model that reviews the hierarchy ('' to skip)")
    ap.add_argument("--prior", type=Path, help="earlier task_hierarchy.csv whose names to reuse "
                    "(default: the newest archive)")
    ap.add_argument("--archive-name", default="previous")
    a = ap.parse_args()
    {"embed": embed, "sweep": lambda: sweep(a.ks), "cluster": lambda: cluster(a.k), "use-leiden": lambda: use_leiden(a.k),
     "name": lambda: name(a.k, a.model, a.workers), "hierarchy": lambda: hierarchy(a.model, a.reviewer, a.prior), "archive": lambda: archive(a.archive_name),
     "apply-check": apply_check, "export": export}[a.step]()


if __name__ == "__main__":
    main()

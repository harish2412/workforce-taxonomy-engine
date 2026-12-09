"""Phase 6: evaluate the same-corpus task topics against O*NET 31.0 (the task side's reference standard).

Mirrors src/evaluate_esco.py. Every task statement is matched to its nearest O*NET task statement
(cosine, same Qwen3-Embedding-8B model). O*NET groups used for purity:
  GWA       Generalized Work Activity, from each O*NET task's Detailed Work Activities (DWA id prefix, 41 GWAs);
            a task linked to several GWAs counts for each, as ESCO's multi-group skills do
  category  the four GWA categories: Information Input, Mental Processes, Work Output, Interacting With Others
  SOC       occupation major group of the O*NET task's occupation (23 groups)
Measures
  coverage      share of statements (and of topics, by centroid) whose nearest O*NET task clears 0.6 / 0.7 / 0.8
  purity        within a topic, share of covered statements in the topic's most common group, vs shuffled topics
  agreement     NMI and ARI between our topics and the nearest-task groups
Runs for the k-means topics and, if present, the Leiden topics of the same size (src/compare_clustering.py).

    python src/evaluate_onet.py --embed       # GPU (Explorer): embed the 18,838 O*NET task statements, once
    python src/evaluate_onet.py               # any machine
Inputs: data/onet/task_statements.csv, tasks_to_dwas.csv, occupation_data.csv (O*NET 31.0 database, public)
Writes outputs/own_tasks/task_onet_coverage.csv (per topic), task_onet_matches.csv (per statement),
       outputs/eval/task_onet_summary.csv (one row per clustering method) and task_onet_report.txt
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

ROOT = Path(__file__).resolve().parents[1]
ONET = ROOT / "data/onet"
ONET_EMB = ROOT / "data/processed/onet_task_embeddings.npy"
META = ROOT / "data/processed/own_task_meta.csv"
EMB = ROOT / "data/processed/own_task_embeddings.npy"
CHOSEN = ROOT / "outputs/own_tasks/chosen_k.json"
TOPICS = ROOT / "outputs/own_tasks/task_topics.csv"
OUT_TOPIC = ROOT / "outputs/own_tasks/task_onet_coverage.csv"
OUT_MATCH = ROOT / "outputs/own_tasks/task_onet_matches.csv"
OUT_SUMMARY = ROOT / "outputs/eval/task_onet_summary.csv"
OUT_REPORT = ROOT / "outputs/eval/task_onet_report.txt"
THRESHOLDS, MAIN = [0.6, 0.7, 0.8], 0.7
N_SHUFFLES, SEED = 20, 42
CATEGORIES = {"4.A.1": "Information Input", "4.A.2": "Mental Processes", "4.A.3": "Work Output",
              "4.A.4": "Interacting With Others"}
SOC = {"11": "Management", "13": "Business and Financial Operations", "15": "Computer and Mathematical",
       "17": "Architecture and Engineering", "19": "Life, Physical, and Social Science",
       "21": "Community and Social Service", "23": "Legal", "25": "Educational Instruction and Library",
       "27": "Arts, Design, Entertainment, Sports, and Media", "29": "Healthcare Practitioners and Technical",
       "31": "Healthcare Support", "33": "Protective Service", "35": "Food Preparation and Serving Related",
       "37": "Building and Grounds Cleaning and Maintenance", "39": "Personal Care and Service",
       "41": "Sales and Related", "43": "Office and Administrative Support", "45": "Farming, Fishing, and Forestry",
       "47": "Construction and Extraction", "49": "Installation, Maintenance, and Repair", "51": "Production",
       "53": "Transportation and Material Moving", "55": "Military Specific"}


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def load_onet():
    t = pd.read_csv(ONET / "task_statements.csv")
    d = pd.read_csv(ONET / "tasks_to_dwas.csv")
    d["gwa"] = d["DWA Element ID"].str.split(".").str[:5].str.join(".")
    names = d.groupby("gwa")["DWA Element Name"].agg(lambda s: s.value_counts().index[0])  # most common DWA
    gwa = d.groupby("Task ID")["gwa"].apply(lambda s: sorted(set(s))).to_dict()
    t["gwa"] = t["Task ID"].map(gwa).apply(lambda v: v if isinstance(v, list) else [])
    t["category"] = t["gwa"].apply(lambda v: sorted({".".join(g.split(".")[:3]) for g in v}))
    t["soc"] = t["O*NET-SOC Code"].str[:2].map(lambda c: [SOC.get(c, c)])
    return t, names


def embed():
    import torch
    from sentence_transformers import SentenceTransformer

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from initiative_engine import load_config

    if not torch.cuda.is_available():
        sys.exit("No GPU visible: run --embed on an Explorer GPU node.")
    t = pd.read_csv(ONET / "task_statements.csv")
    model = SentenceTransformer(load_config()["embedding"].get("model_name", "Qwen/Qwen3-Embedding-8B"),
                                model_kwargs={"torch_dtype": torch.float16})
    v = model.encode(t["Task"].astype(str).tolist(), batch_size=32, show_progress_bar=True)
    np.save(ONET_EMB, v.astype(np.float16))
    print(f"Saved {v.shape} -> {ONET_EMB}")


def purity(topics, options):
    df = pd.DataFrame({"topic": topics, "options": options})
    out = {}
    for t, grp in df.groupby("topic"):
        c = Counter(g for o in grp["options"] for g in o)
        if c:
            top = c.most_common(1)[0][0]
            out[t] = float(np.mean([top in o for o in grp["options"]]))
    return out


def assign(topics, options):
    counts = {}
    for t, o in zip(topics, options):
        counts.setdefault(t, Counter()).update(o)
    return [max(o, key=lambda g: counts[t][g]) if o else "none" for t, o in zip(topics, options)]


def evaluate(method, labels, X, best, best_sim, onet, onet_emb, rng):
    use = best_sim >= MAIN
    t_use = labels[use]
    row = {"method": method, "topics": int(len(set(labels))), "statements": len(labels)}
    for th in THRESHOLDS:
        row[f"statement_coverage_{th}"] = round(float((best_sim >= th).mean()), 4)
    cent = unit(np.stack([X[labels == c].mean(0) for c in sorted(set(labels))]))
    csim = (cent @ onet_emb.T).max(1)
    for th in THRESHOLDS:
        row[f"topic_coverage_{th}"] = round(float((csim >= th).mean()), 4)
    row["median_best_similarity"] = round(float(np.median(best_sim)), 4)
    for level in ("gwa", "category", "soc"):
        opts = [onet[level].iloc[j] for j in best[use]]
        p = np.mean(list(purity(t_use, opts).values()))
        base = np.mean([np.mean(list(purity(rng.permutation(t_use), opts).values())) for _ in range(N_SHUFFLES)])
        lab = assign(t_use, opts)
        row[f"purity_{level}"] = round(float(p), 4)
        row[f"purity_{level}_shuffled"] = round(float(base), 4)
        row[f"nmi_{level}"] = round(float(normalized_mutual_info_score(t_use, lab)), 4)
        row[f"ari_{level}"] = round(float(adjusted_rand_score(t_use, lab)), 4)
    return row


def main():
    meta, X = pd.read_csv(META), unit(np.load(EMB))
    onet, gwa_names = load_onet()
    if not ONET_EMB.exists():
        sys.exit("O*NET tasks not embedded yet: run `python src/evaluate_onet.py --embed` on a GPU node.")
    onet_emb = unit(np.load(ONET_EMB))
    assert len(onet_emb) == len(onet), "O*NET embeddings don't match task_statements.csv"
    k = int(json.loads(CHOSEN.read_text())["k"])
    runs = {"k-means": ROOT / f"data/processed/own_task_labels_k{k}.npy",
            "Leiden": ROOT / f"data/processed/own_task_labels_leiden_k{k}.npy"}
    runs = {m: np.load(p) for m, p in runs.items() if p.exists()}

    best, best_sim = np.empty(len(X), int), np.empty(len(X), np.float32)
    for s in range(0, len(X), 2048):  # nearest O*NET task for every statement, in blocks
        sims = X[s:s + 2048] @ onet_emb.T
        best[s:s + 2048], best_sim[s:s + 2048] = sims.argmax(1), sims.max(1)

    rng = np.random.default_rng(SEED)
    summary = pd.DataFrame([evaluate(m, lab, X, best, best_sim, onet, onet_emb, rng) for m, lab in runs.items()])
    OUT_SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUT_SUMMARY, index=False)

    chosen_method = json.loads(CHOSEN.read_text()).get("method", "k-means")
    labels = runs.get(chosen_method, runs["k-means"])
    meta = meta.assign(topic_id=[f"OT{c:03d}" for c in labels], onet_task=onet["Task"].to_numpy()[best],
                       onet_occupation=onet["Title"].to_numpy()[best], similarity=best_sim.round(3),
                       onet_gwa=["; ".join(onet["gwa"].iloc[j]) for j in best])
    meta[["statement_id", "posting_id", "topic_id", "task_text", "onet_task", "onet_occupation", "similarity",
          "onet_gwa"]].to_csv(OUT_MATCH, index=False)

    names = pd.read_csv(TOPICS).set_index("topic_id") if TOPICS.exists() else pd.DataFrame()
    rows = []
    for c in sorted(set(labels)):
        idx = labels == c
        tid = f"OT{c:03d}"
        cent = unit(X[idx].mean(0))
        order = np.argsort(-(onet_emb @ cent))[:3]
        g = Counter(x for j in best[idx & (best_sim >= MAIN)] for x in onet["gwa"].iloc[j])
        top = g.most_common(1)[0][0] if g else ""
        rows.append({"topic_id": tid, "name": names["name"].get(tid, "") if len(names) else "",
                     "status": names["status"].get(tid, "") if len(names) else "", "size": int(idx.sum()),
                     f"coverage_{MAIN}": round(float((best_sim[idx] >= MAIN).mean()), 3),
                     "mean_similarity": round(float(best_sim[idx].mean()), 3),
                     "centroid_nearest_sim": round(float(onet_emb[order[0]] @ cent), 3),
                     "top_gwa": top, "top_gwa_example_dwa": gwa_names.get(top, ""),
                     "top_gwa_share": round(g[top] / max(sum(1 for j in best[idx & (best_sim >= MAIN)]), 1), 3) if top else np.nan,
                     "nearest_onet_tasks": " | ".join(f"{onet['Task'].iloc[j]} ({onet['Title'].iloc[j]})" for j in order)})
    per = pd.DataFrame(rows)
    OUT_TOPIC.parent.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT_TOPIC, index=False)

    lines = [f"O*NET 31.0 evaluation of the same-corpus task topics ({len(X):,} statements, k = {k})", ""]
    for r in summary.to_dict("records"):
        lines += [f"{r['method']} ({r['topics']} topics)",
                  "  statement coverage: " + ", ".join(f">= {t}: {r[f'statement_coverage_{t}']:.1%}" for t in THRESHOLDS)
                  + f"  (median best similarity {r['median_best_similarity']:.2f})",
                  "  topic coverage (centroid): " + ", ".join(f">= {t}: {r[f'topic_coverage_{t}']:.1%}" for t in THRESHOLDS)]
        for lvl, label in (("gwa", "GWA (41)"), ("category", "GWA category (4)"), ("soc", "SOC major group")):
            lines.append(f"  purity {label}: {r[f'purity_{lvl}']:.1%} vs {r[f'purity_{lvl}_shuffled']:.1%} shuffled; "
                         f"NMI {r[f'nmi_{lvl}']:.2f}, ARI {r[f'ari_{lvl}']:.2f}")
        lines.append("")
    if "status" in per and per["status"].astype(bool).any():
        lines += [f"By topic status ({chosen_method}, mean over topics):",
                  per.groupby("status")[[f"coverage_{MAIN}", "mean_similarity", "top_gwa_share"]].mean().round(3).to_string(), ""]
    lines += ["Least covered topics (postings describe work O*NET does not name):",
              per.sort_values(f"coverage_{MAIN}").head(10)[["topic_id", "name", "size", f"coverage_{MAIN}"]].to_string(index=False)]
    report = "\n".join(lines)
    OUT_REPORT.write_text(report + "\n")
    print(report)
    print(f"\nSaved {OUT_SUMMARY}, {OUT_TOPIC}, {OUT_MATCH}, {OUT_REPORT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embed", action="store_true")
    a = ap.parse_args()
    embed() if a.embed else main()

#!/usr/bin/env python3
"""Build the frontend's local data snapshot from the existing research artifacts.

    cd frontend && npm run data:prepare        # = python3 -B scripts/prepare_snapshot.py

READ-ONLY with respect to the repository: every source file outside frontend/ is opened for reading only, and
nothing in src/ is imported (so no bytecode or caches are written there). All output goes to
frontend/public/data/. The script only re-shapes, joins, counts and validates existing artifacts; it does not
re-run, approximate or re-implement any model, ranking or scoring logic.

Personal contact details (e-mail addresses, phone numbers) inside posting text are masked with a same-length
character, so evidence offsets stay valid.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parent
OUT = FRONTEND / "public" / "data"
SCHEMA_VERSION = "1.0.0"
MASK = "•"

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)")

sources: dict[str, str] = {}
warnings: list[str] = []


def src(rel: str) -> Path:
    p = ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"required source missing: {rel}")
    if rel not in sources:
        sources[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return p


def csv(rel: str, **kw) -> pd.DataFrame:
    return pd.read_csv(src(rel), **kw)


def npy(rel: str) -> np.ndarray:
    return np.load(src(rel), mmap_mode="r")


def mask_pii(text: str) -> tuple[str, int]:
    n = 0

    def rep(m):
        nonlocal n
        n += 1
        return MASK * len(m.group(0))

    text = EMAIL_RE.sub(rep, text)
    text = PHONE_RE.sub(rep, text)
    return text, n


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.ndarray):
        return clean(v.tolist())
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        return round(v, 6)
    if v is pd.NA:
        return None
    return v


def write(name: str, obj) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(clean(obj), ensure_ascii=False, separators=(",", ":"))
    path.write_text(data, encoding="utf-8")
    return len(data)


def nn(v):
    """NaN -> None, else value."""
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    return v


def split_list(v, sep):
    if not isinstance(v, str) or not v.strip():
        return []
    return [x.strip() for x in v.split(sep) if x.strip()]


def main():
    cfg = yaml.safe_load(src("config.yaml").read_text())
    s_cfg, t_cfg = cfg["skills"], cfg["tasks"]
    excluded_skill_ids = set(s_cfg.get("exclude_skill_ids") or [])

    # ------------------------------------------------------------------ skills
    stm = csv(s_cfg["statements_csv"])
    labels = np.asarray(npy(s_cfg["labels_npy"]))
    emb = npy(s_cfg["embeddings_npy"])
    assert len(stm) == len(labels) == emb.shape[0], "skill statements / labels / embeddings misaligned"
    tax = csv(s_cfg["taxonomy_csv"])
    hier = csv("outputs/skill_leiden/skill_hierarchy.csv").set_index("topic_id")
    esco = csv(s_cfg["esco_eval_csv"]).set_index("topic")
    s_topics_raw = csv("outputs/skill_leiden/skill_topics.csv").set_index("topic_id")
    assert tax["skill_id"].is_unique and tax["skill_name"].is_unique
    label_counts = pd.Series(labels).value_counts()

    skills = []
    for r in tax.itertuples():
        h = hier.loc[r.skill_id]
        e = esco.loc[r.skill_id] if r.skill_id in esco.index else None
        n_label = int(label_counts.get(r.skill_id, 0))
        if n_label != int(r.statement_count):
            warnings.append(f"skill {r.skill_id}: statement_count {r.statement_count} != label count {n_label}")
        skills.append({
            "id": int(r.skill_id), "name": r.skill_name, "description": nn(r.short_description),
            "groupId": h["l2_id"], "group": r.parent_group, "domainId": h["l3_id"], "domain": r.top_level_domain,
            "size": int(r.statement_count), "status": r.status, "kind": r.kind, "quality": nn(r.quality_rating),
            "isRequirement": bool(r.kind == "requirement" or r.skill_id in excluded_skill_ids),
            "eligibleForInitiatives": bool(r.skill_id not in excluded_skill_ids),
            "namingReason": nn(s_topics_raw.loc[r.skill_id, "reason"]) if r.skill_id in s_topics_raw.index else None,
            "hierarchyFit": {"simOwnGroup": nn(h["sim_own_group"]), "nearestOtherGroup": nn(h["nearest_other_group"]),
                             "simNearestOther": nn(h["sim_nearest_other"]), "placedBy": nn(h["placed_by"])},
            "esco": None if e is None else {
                "coverage07": nn(e["coverage_0.7"]), "meanSimilarity": nn(e["mean_similarity"]),
                "purityL1": nn(e["purity_l1"]), "purityL2": nn(e["purity_l2"]),
                "topGroupL1": nn(e["top_esco_group_l1"]), "nearest": split_list(e["nearest_esco_skills"], ";")},
        })
    skill_groups = (hier.reset_index()[["l2_id", "l2_name", "l2_description", "l3_id", "l3_name"]]
                    .drop_duplicates("l2_id").rename(columns={"l2_id": "id", "l2_name": "name",
                                                             "l2_description": "description",
                                                             "l3_id": "domainId", "l3_name": "domain"}))
    skill_domains = (hier.reset_index()[["l3_id", "l3_name", "l3_description"]].drop_duplicates("l3_id")
                     .rename(columns={"l3_id": "id", "l3_name": "name", "l3_description": "description"}))
    noise = s_topics_raw.loc[1] if 1 in s_topics_raw.index and 1 not in set(tax.skill_id) else None
    skills_doc = {
        "topics": skills,
        "groups": skill_groups.to_dict("records"),
        "domains": skill_domains.to_dict("records"),
        "unassigned": {"count": int((labels < 0).sum()),
                       "note": ("Statements with label -1: topic removed from the final taxonomy as noise "
                                + (f"('{noise['name']}': {noise['reason']})" if noise is not None else ""))},
        "excludedFromInitiatives": sorted(int(x) for x in excluded_skill_ids),
    }
    write("skills.json", skills_doc)

    write("skill_statements.json", {
        "columns": ["id", "text", "topic", "nPostings", "nMentions", "category", "level"],
        "rows": [[r.statement_id, r.statement, int(l), int(r.n_postings), int(r.n_mentions), r.category, r.level]
                 for r, l in zip(stm.itertuples(), labels)],
    })

    # ------------------------------------------------------------------ tasks
    ttax = csv(t_cfg["taxonomy_csv"])
    thier = csv("outputs/own_tasks/task_hierarchy.csv").set_index("topic_id")
    onet = csv("outputs/own_tasks/task_onet_coverage.csv").set_index("topic_id")
    tstm = csv(t_cfg["statements_csv"], dtype={"posting_id": "int64"})
    temb = npy(t_cfg["embeddings_npy"])
    assert len(tstm) == temb.shape[0], "task statements / embeddings misaligned"
    assert ttax["task_id"].is_unique and ttax["name"].is_unique
    tasks = []
    for r in ttax.itertuples():
        h = thier.loc[r.task_id]
        o = onet.loc[r.task_id] if r.task_id in onet.index else None
        tasks.append({
            "id": r.task_id, "name": r.name, "description": nn(r.description), "status": r.status,
            "size": int(r.size), "postings": int(r.postings), "groupId": r.l2_id, "group": r.l2_name,
            "domainId": r.l3_id, "domain": r.l3_name, "quality": nn(h.get("quality_rating")),
            "jobFamilies": [{"family": m.group(1).strip(), "count": int(m.group(2))}
                            for m in re.finditer(r"([^;]+?)\s*\((\d+)\)", str(r.job_families))],
            "examples": [x for x in [nn(r.example_1), nn(r.example_2), nn(r.example_3)] if x],
            "hierarchyFit": {"simOwnGroup": nn(h["sim_own_group"]), "nearestOtherGroup": nn(h["nearest_other_group"]),
                             "simNearestOther": nn(h["sim_nearest_other"]), "placedBy": nn(h["placed_by"])},
            "onet": None if o is None else {
                "coverage07": nn(o["coverage_0.7"]), "meanSimilarity": nn(o["mean_similarity"]),
                "centroidNearestSim": nn(o["centroid_nearest_sim"]), "topGwa": nn(o["top_gwa"]),
                "topGwaExampleDwa": nn(o["top_gwa_example_dwa"]), "topGwaShare": nn(o["top_gwa_share"]),
                "nearest": split_list(o["nearest_onet_tasks"], " | ")},
        })
    task_groups = (thier.reset_index()[["l2_id", "l2_name", "l2_description", "l3_id", "l3_name"]]
                   .drop_duplicates("l2_id").rename(columns={"l2_id": "id", "l2_name": "name",
                                                            "l2_description": "description",
                                                            "l3_id": "domainId", "l3_name": "domain"}))
    task_domains = (thier.reset_index()[["l3_id", "l3_name", "l3_description"]].drop_duplicates("l3_id")
                    .rename(columns={"l3_id": "id", "l3_name": "name", "l3_description": "description"}))
    write("tasks.json", {"topics": tasks, "groups": task_groups.to_dict("records"),
                         "domains": task_domains.to_dict("records")})

    # ------------------------------------------------------------------ postings (+ PII masking)
    raw = csv("data/raw/sample_postings.csv")
    assert raw["job_id"].is_unique
    desc, pii_total = {}, 0
    for r in raw.itertuples():
        d, n = mask_pii(str(r.description))
        assert len(d) == len(str(r.description))
        desc[int(r.job_id)], pii_total = d, pii_total + n

    # task statements with verified offsets
    t_by_post: dict[int, list] = {}
    grounding_t = csv("outputs/eval/grounding_tasks.csv").set_index("statement_id")["status"].to_dict()
    task_rows, bad_span = [], 0
    for r in tstm.itertuples():
        a, b = (int(x) for x in str(r.evidence_span).split(":"))
        original = str(raw.loc[raw.job_id == r.posting_id, "description"].iloc[0])
        ok = original[a:b] == r.evidence
        bad_span += 0 if ok else 1
        quote = desc[int(r.posting_id)][a:b] if ok else mask_pii(str(r.evidence))[0]
        rec = {"id": r.statement_id, "taskId": r.task_id, "text": r.text, "quote": quote,
               "span": [a, b] if ok else None, "membership": r.membership, "jobId": int(r.posting_id),
               "grounding": grounding_t.get(r.statement_id)}
        task_rows.append(rec)
        t_by_post.setdefault(int(r.posting_id), []).append(rec)
    if bad_span:
        warnings.append(f"{bad_span} task evidence spans did not match the posting text (shown without offsets)")
    write("task_statements.json", {
        "columns": ["id", "taskId", "text", "quote", "jobId", "grounding"],
        "rows": [[x["id"], x["taskId"], x["text"], x["quote"], x["jobId"], x["grounding"]] for x in task_rows]})

    # Gemini v3 skill mentions -> unique statement -> final topic
    links = csv(s_cfg["postings_csv"])
    lab_by_stmt = dict(zip(stm["statement_id"], labels.tolist()))
    s_by_post: dict[int, list] = {}
    not_found = 0
    for r in links.itertuples():
        jid = int(r.job_id)
        q = str(r.quote)
        i = desc_lower_find(desc, raw, jid, q)
        if i < 0:
            not_found += 1
        rec = {"id": r.mention_id, "statementId": r.statement_id, "text": r.text,
               "quote": desc[jid][i:i + len(q)] if i >= 0 else mask_pii(q)[0],
               "span": [i, i + len(q)] if i >= 0 else None, "section": r.section, "level": r.level,
               "category": r.category, "grounded": r.grounded, "topic": int(lab_by_stmt.get(r.statement_id, -1))}
        s_by_post.setdefault(jid, []).append(rec)
    if not_found:
        warnings.append(f"{not_found} Gemini skill quotes not located in posting text")

    # Rule + NLP v2.1 statements (the earlier extractor, for method comparison)
    rule = csv("data/extracted/skill_statements_sample.csv")
    r_by_post: dict[int, list] = {}
    r_nf = 0
    for r in rule.itertuples():
        jid = int(r.job_id)
        if jid not in desc:
            continue
        span = str(r.raw_span) if isinstance(r.raw_span, str) else ""
        i = desc_lower_find(desc, raw, jid, span) if len(span) >= 2 else -1
        if i < 0:
            r_nf += 1
        r_by_post.setdefault(jid, []).append({
            "id": str(r.statement_id), "text": r.statement, "method": r.method,
            "trigger": nn(r.trigger), "section": nn(r.section), "confidence": r.confidence, "kind": nn(r.kind),
            "span": [i, i + len(span)] if i >= 0 else None})

    pred = csv("outputs/seniority/predictions.csv").set_index("job_id")
    index = []
    for r in raw.itertuples():
        jid = int(r.job_id)
        p = pred.loc[jid] if jid in pred.index else None
        sen = None if p is None else {"pJunior": p.p_junior, "pMid": p.p_mid, "pSenior": p.p_senior,
                                      "predicted": p.predicted, "band": nn(p.band),
                                      "crossValidated": bool(p.cross_validated),
                                      "nSkillTopics": int(p.n_skill_topics)}
        sk = s_by_post.get(jid, [])
        tk = t_by_post.get(jid, [])
        meta = {"jobId": jid, "title": r.title, "company": nn(r.company_name), "family": r.job_family,
                "familySource": nn(r.job_family_source), "experienceLevel": r.experience_level,
                "workType": nn(r.formatted_work_type), "location": nn(r.location),
                "nSkillMentions": len(sk), "nTasks": len(tk),
                "nRuleStatements": len(r_by_post.get(jid, [])),
                "skillTopics": sorted({x["topic"] for x in sk if x["topic"] >= 0}),
                "taskTopics": sorted({x["taskId"] for x in tk}), "seniority": sen}
        index.append(meta)
        write(f"postings/{jid}.json", {**meta, "description": desc[jid], "skills": sk, "tasks": tk,
                                       "rule": r_by_post.get(jid, [])})
    write("postings_index.json", index)

    # ------------------------------------------------------------------ task-skill relationships
    mp = csv("outputs/own_tasks/task_skill_mapping.csv", dtype={"task_topic_id": str})
    cz = np.load(src("outputs/cooccurrence/own_task_skill_cooccurrence.npz"), allow_pickle=False)
    t_ids = [t["id"] for t in tasks]
    s_ids = sorted(set(mp["skill_topic_id"].astype(int)))
    assert set(mp["task_topic_id"]) == set(t_ids), "mapping tasks != taxonomy tasks"
    assert set(s_ids) <= {s["id"] for s in skills}, "mapping has unknown skills"
    assert len(mp) == len(t_ids) * len(s_ids) and not mp.duplicated(["task_topic_id", "skill_topic_id"]).any()
    ti = {t: i for i, t in enumerate(t_ids)}
    sj = {s: j for j, s in enumerate(s_ids)}
    shape = (len(t_ids), len(s_ids))
    mats = {k: np.full(shape, np.nan) for k in ["semantic", "cooccurrence", "affinity", "shared", "rank"]}
    for r in mp.itertuples():
        i, j = ti[r.task_topic_id], sj[int(r.skill_topic_id)]
        mats["semantic"][i, j] = r.semantic_score
        mats["cooccurrence"][i, j] = r.cooccurrence_score
        mats["affinity"][i, j] = r.final_affinity
        mats["shared"][i, j] = r.shared_posting_count
        mats["rank"][i, j] = r.rank
    for k, m in mats.items():
        assert not np.isnan(m).any(), f"relationship matrix {k} incomplete"
    t_post = mp.drop_duplicates("task_topic_id").set_index("task_topic_id")["task_postings"].to_dict()
    s_post = mp.drop_duplicates("skill_topic_id").set_index("skill_topic_id")["skill_postings"].to_dict()
    write("relationships.json", {
        "taskIds": t_ids, "skillIds": s_ids,
        "taskPostings": [int(t_post[t]) for t in t_ids], "skillPostings": [int(s_post[s]) for s in s_ids],
        "cooccurrenceWeight": float(mp["cooc_weight"].iloc[0]),
        "cooccurrenceThreshold": clean(cz["threshold"]) if "threshold" in cz.files else None,
        "semantic": np.round(mats["semantic"], 4).tolist(),
        "cooccurrence": np.round(mats["cooccurrence"], 4).tolist(),
        "affinity": np.round(mats["affinity"], 4).tolist(),
        "shared": mats["shared"].astype(int).tolist(),
        "rank": mats["rank"].astype(int).tolist(),
        "source": "outputs/own_tasks/task_skill_mapping.csv",
    })

    # ------------------------------------------------------------------ workforce aggregates (counts only)
    fam_post = raw.groupby("job_family").size().to_dict()
    jf = dict(zip(raw.job_id.astype(int), raw.job_family))
    fs, ft = {}, {}
    for m in index:
        f = jf[m["jobId"]]
        for t in m["skillTopics"]:
            fs[(f, t)] = fs.get((f, t), 0) + 1
        for t in m["taskTopics"]:
            ft[(f, t)] = ft.get((f, t), 0) + 1
    fams = sorted(fam_post)
    s_order = [s["id"] for s in skills]
    write("workforce.json", {
        "families": [{"name": f, "postings": int(fam_post[f]),
                      "skillMentions": sum(len(s_by_post.get(m["jobId"], [])) for m in index if jf[m["jobId"]] == f),
                      "taskStatements": sum(len(t_by_post.get(m["jobId"], [])) for m in index if jf[m["jobId"]] == f)}
                     for f in fams],
        "skillIds": s_order, "taskIds": t_ids,
        "skillPostingsByFamily": [[fs.get((f, s), 0) for s in s_order] for f in fams],
        "taskPostingsByFamily": [[ft.get((f, t), 0) for t in t_ids] for f in fams],
        "note": "Counts are postings (not statements) in the 400-posting sample that contain at least one "
                "statement assigned to the topic.",
    })

    # ------------------------------------------------------------------ seniority + mobility
    write("seniority.json", {
        "summary": csv("outputs/seniority/summary.csv").to_dict("records"),
        "confusion": csv("outputs/seniority/confusion.csv", index_col=0).reset_index().to_dict("records"),
        "byFamily": csv("outputs/seniority/by_family.csv").to_dict("records"),
        "signals": csv("outputs/seniority/topic_signals.csv").to_dict("records"),
        "mobility": csv("outputs/seniority/mobility_by_family.csv").to_dict("records"),
        "bands": {"Junior": ["Internship", "Entry level"], "Mid": ["Associate", "Mid-Senior level"],
                  "Senior": ["Director", "Executive"]},
        "predictionCounts": {"postings": int(len(pred)), "withBand": int(pred["band"].notna().sum()),
                             "crossValidated": int(pred["cross_validated"].sum())},
    })

    # ------------------------------------------------------------------ evaluation
    ev = "outputs/eval/"
    tq_report = src(ev + "test_queries_report.txt").read_text()
    thr = float(re.search(r"threshold t = ([0-9.]+)", tq_report).group(1))
    sec = {}
    for name, pat in [("test", r"Test set \(30 initiatives\)(.*?)\n\n"), ("all", r"Test set \+ gold set \(60 initiatives\)(.*?)\n\n")]:
        m = re.search(pat, tq_report, re.S)
        if m:
            blk = m.group(1)
            sec[name] = {
                "threeWayAccuracy": float(re.search(r"3-way status accuracy: ([0-9.]+)%", blk).group(1)) / 100,
                "inOutAccuracy": float(re.search(r"2-way in scope vs out of scope: ([0-9.]+)%", blk).group(1)) / 100,
                "outOfScopeCaught": float(re.search(r"out-of-scope caught: ([0-9.]+)%", blk).group(1)) / 100,
                "auc": float(re.search(r"AUC of the top task score, in scope vs out of scope: ([0-9.]+)", blk).group(1)),
            }
    gr = src(ev + "grounding_report.txt").read_text()
    teq = src(ev + "task_extraction_quality.txt").read_text()

    def num(pattern, text, cast=float):
        m = re.search(pattern, text)
        return cast(m.group(1).replace(",", "")) if m else None

    sweeps = {}
    for side in ["task", "skill_gemini", "skill"]:
        sweeps[side] = {"rows": csv(f"{ev}leiden_sweep_{side}.csv").to_dict("records"),
                        "choice": json.loads(src(f"{ev}leiden_choice_{side}.json").read_text())}
    rulenlp_esco = csv("outputs/skill_leiden_rulenlp/esco_eval_leiden_rulenlp.csv")
    gemini_esco = csv(s_cfg["esco_eval_csv"])

    def wcov(e):
        return float((e["coverage_0.7"] * e["size"]).sum() / e["size"].sum())

    write("evaluation.json", {
        "extraction": {
            "lexical": csv(ev + "extractor_comparison.csv").to_dict("records"),
            "semantic": csv(ev + "extractor_comparison_semantic.csv").to_dict("records"),
            "lexicalByFamily": csv(ev + "extractor_comparison_by_family.csv").to_dict("records"),
            "semanticByFamily": csv(ev + "extractor_comparison_by_family_semantic.csv").to_dict("records"),
            "decisionLexical": src(ev + "extractor_decision.txt").read_text().strip(),
            "decisionSemantic": src(ev + "extractor_decision_semantic.txt").read_text().strip(),
            "taskExtraction": {
                "extractor": "claude-opus-5-5", "verifier": "claude-sonnet-5-5",
                "kept": num(r"kept after deterministic checks: ([0-9,]+)", teq, int),
                "duties": num(r"verdicts: duty ([0-9,]+)", teq, int),
                "precision": num(r"automated precision \(share judged duty\): ([0-9.]+)", teq),
                "recall": num(r"automated recall .*?: ([0-9.]+)", teq),
                "raw": teq.strip()},
        },
        "clustering": {"comparison": csv(ev + "clustering_method_comparison.csv").to_dict("records"),
                       "sweeps": sweeps},
        "reference": {
            "escoWeightedCoverage": {"gemini": wcov(gemini_esco), "ruleNlpAblation": wcov(rulenlp_esco)},
            "escoStatements": int(gemini_esco["size"].sum()),
            "onetSummary": csv(ev + "task_onet_summary.csv").to_dict("records"),
            "onetReport": src(ev + "task_onet_report.txt").read_text().strip(),
        },
        "initiatives": {
            "goldSummary": csv(ev + "gold_eval_summary.csv").to_dict("records"),
            "goldPerInitiative": csv(ev + "gold_eval_per_initiative.csv").to_dict("records"),
            "activeConfig": {"alpha": cfg["scoring"]["alpha"], "coocWeight": cfg["scoring"]["cooc_weight"],
                             "llmDecomposition": bool(cfg["llm"]["enabled"]),
                             "dedupe": cfg["scoring"].get("dedupe_threshold") is not None,
                             "topTasks": cfg["scoring"]["top_tasks"], "topSkills": cfg["scoring"]["top_skills"],
                             "dedupeThreshold": cfg["scoring"].get("dedupe_threshold")},
        },
        "scope": {"threshold": thr, "results": csv(ev + "test_queries_results.csv").to_dict("records"),
                  "report": sec, "rule": "out_of_scope if no top-5 task >= t; partial if exactly one; supported if two or more"},
        "grounding": {
            "taskStatements": num(r"Task statements: ([0-9,]+)", gr, int),
            "taskExact": num(r"quote reproduced exactly at its span: ([0-9,]+)", gr, int),
            "skillStatements": num(r"Skill statements in the taxonomy: ([0-9,]+)", gr, int),
            "skillVerbatim": num(r"found verbatim in at least one source posting: ([0-9,]+)", gr, int),
            "goldEvidenceQuotes": num(r"Evidence shown for the gold initiatives: ([0-9,]+) quotes", gr, int),
            "failures": int(len(csv(ev + "grounding_failures.csv"))),
            "raw": gr.strip()},
        "hierarchyReview": {
            "skill": csv("outputs/skill_leiden/skill_hierarchy_review.csv").to_dict("records"),
            "task": csv("outputs/own_tasks/task_hierarchy_review.csv").to_dict("records"),
            "skillRenames": csv("outputs/skill_leiden/skill_hierarchy_renames.csv").to_dict("records"),
            "taskRenames": csv("outputs/own_tasks/task_hierarchy_renames.csv").to_dict("records")},
        "llmUsage": csv(ev + "token_usage_summary.csv").to_dict("records"),
        "historicalNotIncluded": [
            "outputs/eval/gold_eval_summary_own_tasks.csv (earlier k-means/Section-A configuration)",
            "outputs/eval/esco_subsets.csv and outputs/topics/* (k=100 Rule + NLP taxonomy)",
            "outputs/eval/hierarchy_metrics_current.csv and hierarchy_comparison*.csv (k=100 hierarchy, despite the name)",
            "outputs/figures/*.png (k-means k=30/80/100)"],
    })

    # ------------------------------------------------------------------ initiatives (genuine outputs only)
    t_by_name = {t["name"]: t["id"] for t in tasks}
    s_by_name = {s["name"]: s["id"] for s in skills}
    gold = csv(cfg["gold_set"]["csv"])
    per = csv(ev + "gold_eval_per_initiative.csv").set_index("initiative_id")
    tqr = csv(ev + "test_queries_results.csv")
    tqr_by_text = {r.initiative: r for r in tqr.itertuples()}
    tqs = csv("data/eval/test_queries.csv")

    def ranked(names, lookup):
        out = []
        for k, n in enumerate(split_list(names, "|"), 1):
            if n not in lookup:
                warnings.append(f"evaluation output name not in taxonomy: {n}")
            out.append({"rank": k, "id": lookup.get(n), "name": n})
        return out

    def scope(text):
        r = tqr_by_text.get(text)
        if r is None:
            return None
        return {"queryId": r.query_id, "predictedStatus": r.predicted_status, "expectedStatus": r.expected_status,
                "topTaskScore": r.top_task_score, "tasksAboveThreshold": int(r.tasks_above_threshold),
                "topTask": {"id": t_by_name.get(r.top_task), "name": r.top_task},
                "topSkill": {"id": s_by_name.get(r.top_skill), "name": r.top_skill},
                "correct": bool(r.correct), "note": nn(r.note)}

    inits = []
    for i, text in enumerate(cfg.get("demo_initiatives", []), 1):
        inits.append({"id": f"D{i:02d}", "text": text, "source": "demo", "expectedStatus": None,
                      "expected": None, "evaluation": None, "scope": scope(text), "fullPlan": None})
    for r in gold.itertuples():
        p = per.loc[r.initiative_id] if r.initiative_id in per.index else None
        inits.append({
            "id": f"G{int(r.initiative_id):02d}", "text": r.initiative_name, "source": "gold set",
            "expectedStatus": "supported",
            "expected": {"tasks": ranked(str(r.expected_tasks).replace(";", "|"), t_by_name),
                         "skills": ranked(str(r.expected_skills).replace(";", "|"), s_by_name),
                         "reviewedRemap": {"task": r.reviewed_task, "skill": r.reviewed_skill}},
            "evaluation": None if p is None else {
                "topTasks": ranked(p.top_tasks, t_by_name), "topSkills": ranked(p.top_skills, s_by_name),
                "topTaskScore": p.top_task_score, "weakMatch": bool(p.weak_match),
                "metrics": {k: p[k] for k in per.columns if "@" in k}},
            "scope": scope(r.initiative_name), "fullPlan": None})
    for r in tqs.itertuples():
        if any(x["text"] == r.initiative for x in inits):
            continue
        inits.append({"id": r.query_id, "text": r.initiative, "source": "test set",
                      "expectedStatus": r.expected_status, "note": nn(r.note), "expected": None,
                      "evaluation": None, "scope": scope(r.initiative), "fullPlan": None})
    write("initiatives.json", {
        "threshold": thr, "activeConfig": {"alpha": cfg["scoring"]["alpha"], "coocWeight": cfg["scoring"]["cooc_weight"],
                                           "llmDecomposition": bool(cfg["llm"]["enabled"])},
        "initiatives": inits,
        "fullPlansAvailable": False,
        "note": ("No complete initiative plan responses (per-item scores, direct/via-task components, evidence) "
                 "exist as local files. 'evaluation' and 'scope' are genuine engine outputs recorded by the team's "
                 "evaluation runs; 'fullPlan' stays null until the backend team supplies plan responses."),
    })

    # ------------------------------------------------------------------ manifest
    counts = {
        "postings": len(raw), "jobFamilies": int(raw.job_family.nunique()),
        "skillMentions": len(links), "uniqueSkillStatements": len(stm),
        "skillStatementsInTopics": int((labels >= 0).sum()), "unassignedSkillStatements": int((labels < 0).sum()),
        "skillTopics": len(skills), "skillTopicsSkillKind": sum(1 for s in skills if s["kind"] == "skill"),
        "requirementTopics": sum(1 for s in skills if s["isRequirement"]),
        "skillTopicsEligible": sum(1 for s in skills if s["eligibleForInitiatives"]),
        "skillGroups": int(tax.parent_group.nunique()), "skillDomains": int(tax.top_level_domain.nunique()),
        "taskStatements": len(tstm), "taskTopics": len(tasks), "taskGroups": int(ttax.l2_name.nunique()),
        "taskDomains": int(ttax.l3_name.nunique()), "taskSkillPairs": len(mp),
        "ruleNlpStatements": len(rule), "initiativeExamples": len(inits),
        "piiMaskedSpans": pii_total, "embeddingDim": int(emb.shape[1]),
        "leidenSkillTopicsSelected": int(sweeps["skill_gemini"]["choice"]["topics"]),
    }
    manifest = {
        "snapshotVersion": "wte-snapshot-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"),
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": "frontend/scripts/prepare_snapshot.py",
        "activeConfig": {"file": "config.yaml", "skills": {k: s_cfg[k] for k in
                                                             ["statements_csv", "embeddings_npy", "labels_npy",
                                                              "taxonomy_csv", "esco_eval_csv", "postings_csv"]},
                         "tasks": {k: t_cfg[k] for k in ["taxonomy_csv", "statements_csv", "embeddings_npy"]},
                         "goldSet": cfg["gold_set"]["csv"], "scoring": cfg["scoring"],
                         "embeddingModel": cfg["embedding"]["model_name"],
                         "extractionLlm": cfg.get("extraction_llm"), "llmDecomposition": bool(cfg["llm"]["enabled"])},
        "counts": counts,
        "sources": [{"path": k, "sha256": v} for k, v in sorted(sources.items())],
        "privacy": {"piiMasking": "e-mail addresses and phone numbers in posting text replaced with same-length "
                                  f"'{MASK}' characters", "maskedSpans": pii_total},
        "missingCapabilities": [
            {"id": "full-initiative-plans", "detail": "Full plans come from Supabase; the offline snapshot has summaries."},
            {"id": "live-inference", "detail": "New initiatives are planned live when src/api.py runs on a GPU."},
            {"id": "semantic-search", "detail": "Only 277 cached query vectors; new text cannot be embedded on CPU."},
            {"id": "live-extraction", "detail": "No API endpoint for live job-description extraction."},
            {"id": "supabase-remote", "detail": "Supabase is read-only: the frontend reads it but cannot change it."}],
        "warnings": warnings,
    }
    write("manifest.json", manifest)
    print(json.dumps({"out": str(OUT), "counts": counts, "warnings": warnings}, indent=2))


_lower_cache: dict[int, str] = {}


def desc_lower_find(desc, raw, jid, needle):
    """First case-insensitive position of needle in the ORIGINAL posting text (masking keeps length)."""
    if jid not in _lower_cache:
        _lower_cache[jid] = str(raw.loc[raw.job_id == jid, "description"].iloc[0]).lower()
    return _lower_cache[jid].find(needle.lower()) if needle else -1


if __name__ == "__main__":
    sys.exit(main())

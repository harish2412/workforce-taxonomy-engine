"""Rebuild the skill hierarchy (domains -> groups) with an LLM, keeping the 107 leaf topics unchanged,
then compare it with the current Ward-based hierarchy on the same measures.

Leaf-level results (ESCO coverage/purity, gold set) do not change; only group and domain assignments do.

    python src/rebuild_hierarchy.py                                # propose, repair, evaluate, LLM-judge both
    python src/rebuild_hierarchy.py --judge-model claude-fable-5-2 # judge with a different model than the builder
    python src/rebuild_hierarchy.py --flexible-requirements        # let the LLM decide which candidate
                                                                   # requirement topics are really requirements
    python src/rebuild_hierarchy.py --no-judge                     # skip the LLM coherence review

Writes:
  outputs/topics/hierarchy_k100_v2.csv        one row per leaf: skill_id, skill_name, parent_group, top_level_domain, ...
  outputs/eval/hierarchy_comparison.csv       current vs v2 on every measure
  outputs/eval/hierarchy_judgements.csv       per-node LLM verdicts for both hierarchies
To use v2 in the demo, set skills.hierarchy_override_csv in config.yaml to outputs/topics/hierarchy_k100_v2.csv.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hierarchy_eval import current_assignment, hierarchy_metrics, load_base  # noqa: E402
from initiative_engine import load_config  # noqa: E402
from llm import LLM  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REQ_DOMAIN = "Job Requirements & Work Conditions"
# kept word-for-word identical to the first version of the prompt, so earlier cached runs are reused
STRICT_RULE = ("These ids are job requirements or work conditions, not skills: {ids}.\n"
               f'   Put all of them, and nothing else, in one domain named exactly "{REQ_DOMAIN}".')
FLEXIBLE_RULE = ("These ids are candidate job requirements or work conditions (degrees, licences, certifications, "
                 "schedules, travel, physical demands, generic hiring terms): {ids}. Put the ones that state a "
                 f'requirement or condition rather than a capability in one domain named exactly "{REQ_DOMAIN}". '
                 "Place any that describe a real capability in the skill domain where it fits. Any other leaf that "
                 "is clearly a requirement rather than a skill may also go in that domain.")
# higher is better for these; the comparison counts wins on them
BETTER_HIGH = ["group_silhouette", "domain_silhouette", "group_esco_purity_l1", "domain_esco_purity_l1",
               "group_coherent_share", "domain_coherent_share"]
BETTER_LOW = ["single_child_groups"]


def leaf_table(tax: pd.DataFrame, esco: pd.DataFrame) -> str:
    top = dict(zip(esco["topic"], esco["top_esco_group_l1"].fillna("")))
    lines = []
    for r in tax.itertuples():
        desc = str(r.short_description).replace("\n", " ").replace("|", "/")[:160]
        lines.append(f"{r.skill_id} | {r.skill_name} | {desc} | {r.status} | {r.statement_count} | {top.get(r.skill_id, '')}")
    return "\n".join(lines)


def propose(llm: LLM, tax: pd.DataFrame, esco: pd.DataFrame, req_ids: list[int], flexible: bool) -> dict:
    rule = (FLEXIBLE_RULE if flexible else STRICT_RULE).format(ids=", ".join(map(str, sorted(req_ids))))
    prompt = (ROOT / "prompts/hierarchy_rebuild.txt").read_text().format(
        n_leaves=len(tax), leaves=leaf_table(tax, esco), requirement_rule=rule)
    return llm.complete_json(prompt, tag="sprint6_hierarchy_rebuild")


def to_assignment(proposal: dict, tax: pd.DataFrame, cent: dict, req_ids: set,
                  strict: bool = True) -> tuple[pd.DataFrame, list[str]]:
    """Flatten the LLM proposal and repair it: missing/duplicate leaves, single-child groups, requirement branch."""
    notes, rows, seen = [], [], set()
    valid = set(tax["skill_id"])
    for d in proposal.get("domains", []):
        for g in d.get("groups", []):
            for lid in g.get("leaf_ids", []):
                try:
                    lid = int(lid)
                except (TypeError, ValueError):
                    continue
                if lid not in valid:
                    notes.append(f"ignored unknown leaf id {lid}")
                    continue
                if lid in seen:
                    notes.append(f"leaf {lid} assigned twice; kept the first")
                    continue
                seen.add(lid)
                rows.append({"skill_id": lid, "parent_group": g["name"].strip(), "top_level_domain": d["name"].strip(),
                             "group_description": g.get("description", ""), "domain_description": d.get("description", "")})
    a = pd.DataFrame(rows)

    def group_centroids(df):
        out = {}
        for gname, gd in df.groupby("parent_group"):
            v = np.mean([cent[i] for i in gd["skill_id"]], axis=0)
            out[gname] = v / np.linalg.norm(v)
        return out

    def nearest_group(leaf, df, restrict_domain=None, exclude=None):
        cands = df if restrict_domain is None else df[df["top_level_domain"] == restrict_domain]
        gc = group_centroids(cands)
        gc = {k: v for k, v in gc.items() if k != exclude}
        if not gc:
            return None
        return max(gc, key=lambda k: float(cent[leaf] @ gc[k]))

    def put(df, leaf, gname, why):
        src = df[df["parent_group"] == gname].iloc[0]
        new = {"skill_id": leaf, "parent_group": gname, "top_level_domain": src["top_level_domain"],
               "group_description": src["group_description"], "domain_description": src["domain_description"]}
        notes.append(why)
        return pd.concat([df[df["skill_id"] != leaf], pd.DataFrame([new])], ignore_index=True)

    for leaf in sorted(valid - seen):  # leaves the LLM forgot
        domain = REQ_DOMAIN if strict and leaf in req_ids and (a["top_level_domain"] == REQ_DOMAIN).any() else None
        g = nearest_group(leaf, a, domain)
        a = put(a, leaf, g, f"leaf {leaf} was missing; placed in nearest group '{g}'")

    for leaf in sorted(req_ids & valid if strict else set()):  # enforce the requirements branch (strict mode)
        if (a["top_level_domain"] == REQ_DOMAIN).any() and a.loc[a["skill_id"] == leaf, "top_level_domain"].iloc[0] != REQ_DOMAIN:
            g = nearest_group(leaf, a, REQ_DOMAIN)
            a = put(a, leaf, g, f"requirement leaf {leaf} moved into '{g}'")

    for _ in range(10):  # merge single-child groups into the nearest group of the same domain
        sizes = a["parent_group"].value_counts()
        singles = sizes[sizes == 1].index.tolist()
        if not singles:
            break
        gname = singles[0]
        leaf = int(a.loc[a["parent_group"] == gname, "skill_id"].iloc[0])
        dom = a.loc[a["parent_group"] == gname, "top_level_domain"].iloc[0]
        target = nearest_group(leaf, a, dom, exclude=gname) or nearest_group(leaf, a, None, exclude=gname)
        a = put(a, leaf, target, f"single-child group '{gname}' merged into '{target}'")

    names = dict(zip(tax["skill_id"], tax["skill_name"]))
    a["skill_name"] = a["skill_id"].map(names)
    a["branch"] = np.where(a["top_level_domain"] == REQ_DOMAIN, "requirement", "skill")
    cols = ["skill_id", "skill_name", "parent_group", "top_level_domain", "branch", "group_description",
            "domain_description"]
    return a[cols].sort_values(["top_level_domain", "parent_group", "skill_name"]).reset_index(drop=True), notes


def judge(llm: LLM, assign: pd.DataFrame, label: str) -> pd.DataFrame:
    template = (ROOT / "prompts/hierarchy_judge.txt").read_text()
    rows = []
    for gname, gd in assign.groupby("parent_group"):
        members = "\n".join(f"- {n}" for n in gd["skill_name"])
        out = llm.complete_json(template.format(level="group", name=gname, members=members), tag="sprint6_hierarchy_judge")
        rows.append({"hierarchy": label, "level": "group", "node": gname, "children": len(gd), **out})
    for dname, dd in assign.groupby("top_level_domain"):
        members = "\n".join(f"- {g}: " + ", ".join(gg["skill_name"]) for g, gg in dd.groupby("parent_group"))
        out = llm.complete_json(template.format(level="domain", name=dname, members=members), tag="sprint6_hierarchy_judge")
        rows.append({"hierarchy": label, "level": "domain", "node": dname, "children": dd["parent_group"].nunique(), **out})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--judge-model", default=None, help="model for the coherence review (default: the builder model)")
    ap.add_argument("--flexible-requirements", action="store_true")
    a = ap.parse_args()

    cfg = load_config()
    llm = LLM(cfg["llm"])
    judge_llm = LLM({**cfg["llm"], "model": a.judge_model}) if a.judge_model else llm
    tax, matches, cent = load_base(cfg)
    esco = pd.read_csv(ROOT / cfg["skills"]["esco_eval_csv"])
    req_ids = set(cfg["skills"].get("exclude_skill_ids", []))

    print(f"Asking {llm.provider}/{llm.model} for a new hierarchy over {len(tax)} leaves...")
    proposal = propose(llm, tax, esco, sorted(req_ids), a.flexible_requirements)
    v2, notes = to_assignment(proposal, tax, cent, req_ids, strict=not a.flexible_requirements)
    out_h = ROOT / "outputs/topics/hierarchy_k100_v2.csv"
    v2.to_csv(out_h, index=False)
    print(f"Saved {out_h}  ({v2['parent_group'].nunique()} groups, {v2['top_level_domain'].nunique()} domains)")
    for n in notes:
        print("  repair:", n)
    req_now = set(v2.loc[v2["branch"] == "requirement", "skill_id"])
    print(f"Requirement branch: {len(req_now)} topics "
          f"(moved out of the candidate list: {sorted(req_ids - req_now) or 'none'}; "
          f"added: {sorted(req_now - req_ids) or 'none'})")

    cur = current_assignment(cfg)
    results = {"current (Ward)": hierarchy_metrics(cur, matches, cent), "v2 (LLM-guided)": hierarchy_metrics(v2, matches, cent)}

    out = ROOT / "outputs/eval"
    out.mkdir(parents=True, exist_ok=True)
    if not a.no_judge:
        print(f"LLM review ({judge_llm.provider}/{judge_llm.model}) of every group and domain in both hierarchies...")
        j = pd.concat([judge(judge_llm, cur, "current (Ward)"), judge(judge_llm, v2, "v2 (LLM-guided)")],
                      ignore_index=True)
        j["judge_model"] = judge_llm.model
        j.to_csv(out / "hierarchy_judgements.csv", index=False)
        for label in results:
            for level in ("group", "domain"):
                jj = j[(j["hierarchy"] == label) & (j["level"] == level)]
                results[label][f"{level}_coherent_share"] = round((jj["verdict"] == "coherent").mean(), 3)

    comp = pd.DataFrame(results)
    comp.to_csv(out / "hierarchy_comparison.csv")
    print("\n" + comp.to_string())

    wins = sum(comp.loc[k, "v2 (LLM-guided)"] > comp.loc[k, "current (Ward)"] for k in BETTER_HIGH if k in comp.index)
    wins += sum(comp.loc[k, "v2 (LLM-guided)"] < comp.loc[k, "current (Ward)"] for k in BETTER_LOW if k in comp.index)
    total = sum(k in comp.index for k in BETTER_HIGH + BETTER_LOW)
    print(f"\nv2 is better on {wins} of {total} measures.")
    print("If you adopt it: set skills.hierarchy_override_csv: outputs/topics/hierarchy_k100_v2.csv in config.yaml, "
          "then review the group names by hand.")
    if a.flexible_requirements:
        print("Flexible mode: to drop the v2 requirement branch from demo answers, set "
              "skills.exclude_requirement_branch: true in config.yaml.")
    print(f"LLM cache hits this run: {llm.cache_hits + (judge_llm.cache_hits if judge_llm is not llm else 0)}. "
          f"Token log: {llm.token_log}")


if __name__ == "__main__":
    main()

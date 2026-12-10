"""Run the Workforce Taxonomy Engine pipeline with one command.

    python run_pipeline.py                 # rebuild everything from the reviewed taxonomy (the normal run)
    python run_pipeline.py --full          # also re-extract, re-embed, re-cluster and re-name from raw postings
    python run_pipeline.py --list          # show every step, its stage and what it needs
    python run_pipeline.py --dry-run       # print the commands without running them
    python run_pipeline.py --from gold     # start at a step (by name)
    python run_pipeline.py --only esco,onet

Two kinds of run:

* The normal run starts from the taxonomies as they stand, including the human review stored in
  outputs/review/. It applies the review, exports both taxonomies, re-runs every evaluation and rebuilds the
  database files, the frontend snapshot and the token report. It makes no LLM calls and needs no GPU.
* --full adds the steps before that: extraction, embeddings, the Leiden sweeps, naming and hierarchy. Every LLM
  answer is cached, so with unchanged prompts these cost nothing, but naming and hierarchy rewrite the review
  sheets in outputs/review/. They are copied to outputs/review/backup_<time>/ first, and the human review has
  to be redone on the new sheets.

GPU steps run only when a CUDA GPU is visible (an Explorer GPU node); otherwise they are skipped and the saved
embeddings in the repo are used. A step whose input file is missing (for example the ESCO embeddings, which are
too large for git) is skipped with the command that rebuilds it. Every step is logged with its time to
outputs/logs/pipeline.log, and the run stops at the first step that fails.
"""
from __future__ import annotations

import argparse
import logging
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
LOG_PATH = ROOT / "outputs/logs/pipeline.log"
REVIEW = ROOT / "outputs/review"


@dataclass
class Step:
    name: str
    stage: str
    cmd: list[str]
    about: str
    full_only: bool = False      # runs only with --full
    gpu: bool = False            # needs a CUDA GPU
    llm: bool = False            # may call an LLM (answers are cached)
    rewrites_review: bool = False
    needs: list[str] = field(default_factory=list)   # input files that must exist
    fix: str = ""                # how to create a missing input
    cwd: str = "."


def py(*args: str) -> list[str]:
    return [PY, *args]


STEPS = [
    # ---- extract: postings -> statements
    Step("extract-skills", "extract", py("src/gemini_extraction.py", "--variant", "v3"),
         "Gemini v3 skill extraction from the 400 postings", full_only=True, llm=True),
    Step("skill-statements", "extract", py("src/build_gemini_statements.py", "--embed"),
         "unique skill statements and their embeddings", full_only=True, gpu=True),
    Step("extract-tasks", "extract", py("src/task_extraction.py"),
         "duty extraction and check (Claude Opus 5.5, Claude Sonnet 5.5)", full_only=True, llm=True),
    Step("task-embed", "extract", py("src/task_taxonomy.py", "embed"),
         "duty statement embeddings", full_only=True, gpu=True),
    # ---- cluster
    Step("sweep-tasks", "cluster", py("src/leiden_sweep.py", "--side", "task"),
         "Leiden sweep and topic count for tasks", full_only=True),
    Step("sweep-skills", "cluster", py("src/leiden_sweep.py", "--side", "skill_gemini"),
         "Leiden sweep and topic count for skills", full_only=True),
    # ---- label: names and hierarchy (rewrites the review sheets)
    Step("name-tasks", "label", py("src/task_taxonomy.py", "name"),
         "name the task topics", full_only=True, llm=True, rewrites_review=True),
    Step("hierarchy-tasks", "label", py("src/task_taxonomy.py", "hierarchy"),
         "task groups and domains, with the second-model review", full_only=True, llm=True, rewrites_review=True),
    Step("name-skills", "label", py("src/skill_taxonomy.py", "name"),
         "name the skill topics", full_only=True, llm=True, rewrites_review=True),
    Step("hierarchy-skills", "label", py("src/skill_taxonomy.py", "hierarchy"),
         "skill groups and domains, with the second-model review", full_only=True, llm=True, rewrites_review=True),
    Step("gold-remap-tasks", "label",
         py("src/remap_gold.py", "--side", "task", "--old", "outputs/archive/own_tasks_k60"),
         "suggest gold task labels on the new topics", full_only=True, rewrites_review=True),
    Step("gold-remap-skills", "label", py("src/remap_gold.py", "--side", "skill"),
         "suggest gold skill labels on the new topics", full_only=True, rewrites_review=True),
    # ---- apply: the human review, then the engine inputs
    Step("apply-tasks", "apply", py("src/task_taxonomy.py", "apply-check"),
         "apply the reviewed task names and group moves"),
    Step("export-tasks", "apply", py("src/task_taxonomy.py", "export"),
         "write the task taxonomy the engine reads"),
    Step("apply-skills", "apply", py("src/skill_taxonomy.py", "apply-check"),
         "apply the reviewed skill names and group moves"),
    Step("export-skills", "apply", py("src/skill_taxonomy.py", "export"),
         "write the skill taxonomy the engine reads"),
    Step("gold-tasks", "apply", py("src/remap_gold.py", "--side", "task", "--apply"),
         "write the reviewed gold task labels"),
    Step("gold-skills", "apply", py("src/remap_gold.py", "--side", "skill", "--apply"),
         "write the reviewed gold skill labels"),
    # ---- evaluate
    Step("esco", "evaluate",
         py("src/evaluate_esco.py", "--labels", "data/processed/skill_leiden_labels.npy",
            "--topics", "outputs/skill_leiden/topics.csv", "--emb", "data/processed/gemini_embeddings.npy",
            "--statements", "data/processed/gemini_unique_statements.csv", "--tag", "leiden"),
         "ESCO coverage, purity and nearest-neighbour agreement",
         needs=["data/processed/esco_embeddings.npy"], fix="python src/embed_esco.py (GPU)"),
    Step("onet", "evaluate", py("src/evaluate_onet.py"), "O*NET coverage and work-activity purity",
         needs=["data/processed/onet_task_embeddings.npy"], fix="python src/evaluate_onet.py --embed (GPU)"),
    Step("cooccurrence", "evaluate", py("src/cooccurrence.py", "--direct"),
         "task to skill links from similarity and shared postings"),
    Step("seniority", "evaluate", py("src/seniority.py"), "junior vs senior from skills"),
    Step("mobility", "evaluate", py("src/internal_mobility.py"), "junior to senior skill gaps per family"),
    Step("gold", "evaluate", py("src/evaluate_gold.py", "--compare", "--cooc"),
         "gold set results and the status threshold"),
    Step("grounding", "evaluate", py("src/verify_grounding.py"), "every quote found in its posting"),
    Step("test-set", "evaluate", py("src/evaluate_test_queries.py"), "held-out test set, status accuracy"),
    Step("compare-tasks", "evaluate", py("src/compare_clustering.py", "--side", "task"),
         "Leiden vs k-means stability, tasks"),
    Step("compare-skills", "evaluate", py("src/compare_clustering.py", "--side", "skill_gemini"),
         "Leiden vs k-means stability, skills"),
    # ---- publish
    Step("demo-cache", "publish", py("src/precompute.py", "--embed"),
         "embed the demo initiatives so the frontend works without a GPU", gpu=True),
    Step("database", "publish", py("src/export_supabase.py", "--dump"),
         "database files and supabase/schema.sql (load with --load and the secret key)"),
    Step("frontend-data", "publish", ["npm", "run", "-s", "data:prepare"],
         "frontend data snapshot", cwd="frontend"),
    Step("tokens", "publish", py("src/token_report.py"), "LLM token report"),
]


def gpu_available() -> bool:
    try:
        import torch
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def setup_log() -> logging.Logger:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("pipeline")
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    for h in (logging.FileHandler(LOG_PATH), logging.StreamHandler(sys.stdout)):
        h.setFormatter(fmt)
        log.addHandler(h)
    return log


def list_steps():
    print(f"{'step':<18} {'stage':<9} {'run':<7} needs")
    for s in STEPS:
        tags = [t for t, on in [("GPU", s.gpu), ("LLM", s.llm), ("rewrites review", s.rewrites_review)] if on]
        need = ", ".join(tags + s.needs) or "-"
        print(f"{s.name:<18} {s.stage:<9} {'--full' if s.full_only else 'always':<7} {need}")
        print(f"{'':<18} {s.about}")


def select(args) -> list[Step]:
    names = [s.name for s in STEPS]
    steps = [s for s in STEPS if args.full or not s.full_only]
    if args.only:
        want = [w.strip() for w in args.only.split(",") if w.strip()]
        bad = [w for w in want if w not in names]
        if bad:
            sys.exit(f"Unknown step(s): {', '.join(bad)}. See --list.")
        steps = [s for s in STEPS if s.name in want]
    if args.from_step:
        if args.from_step not in names:
            sys.exit(f"Unknown step: {args.from_step}. See --list.")
        start = names.index(args.from_step)
        steps = [s for s in steps if names.index(s.name) >= start]
    return steps


def backup_review(log):
    dest = REVIEW / f"backup_{datetime.now():%Y%m%d_%H%M%S}"
    dest.mkdir(parents=True)
    for f in REVIEW.glob("*.csv"):
        shutil.copy2(f, dest / f.name)
    log.warning("Review sheets copied to %s. Naming and hierarchy will rewrite them, so the human review "
                "must be redone on the new sheets.", dest.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true", help="also extract, embed, cluster and name from raw postings")
    ap.add_argument("--list", action="store_true", help="list the steps and exit")
    ap.add_argument("--dry-run", action="store_true", help="print the commands without running them")
    ap.add_argument("--from", dest="from_step", metavar="STEP", help="start at this step")
    ap.add_argument("--only", metavar="STEPS", help="comma-separated steps to run")
    ap.add_argument("--skip-gpu", action="store_true", help="skip GPU steps even when a GPU is visible")
    args = ap.parse_args()

    if args.list:
        try:
            list_steps()
        except BrokenPipeError:   # output piped into head
            pass
        return
    steps = select(args)
    log = setup_log()
    has_gpu = gpu_available() and not args.skip_gpu
    log.info("Pipeline start: %d steps, %s, GPU %s", len(steps), "full rebuild" if args.full else "normal run",
             "available" if has_gpu else "not used")

    if not args.dry_run and any(s.rewrites_review for s in steps):
        backup_review(log)

    done, skipped, t0 = 0, [], time.time()
    for i, s in enumerate(steps, 1):
        head = f"[{i}/{len(steps)}] {s.name}"
        if s.gpu and not has_gpu:
            log.info("%s skipped: needs a GPU (saved results are used)", head)
            skipped.append(s.name)
            continue
        missing = [n for n in s.needs if not (ROOT / n).exists()]
        if missing:
            log.warning("%s skipped: missing %s. Create it with: %s", head, ", ".join(missing), s.fix)
            skipped.append(s.name)
            continue
        shown = " ".join(c if c != PY else "python" for c in s.cmd)
        if args.dry_run:
            log.info("%s would run (in %s): %s", head, s.cwd, shown)
            continue
        log.info("%s start: %s", head, s.about)
        start = time.time()
        r = subprocess.run(s.cmd, cwd=ROOT / s.cwd)
        took = time.time() - start
        if r.returncode != 0:
            log.error("%s failed after %.0fs (exit %d): %s", head, took, r.returncode, shown)
            log.error("Fix the error above, then resume with: python run_pipeline.py --from %s%s",
                      s.name, " --full" if args.full else "")
            sys.exit(r.returncode)
        log.info("%s done in %.0fs", head, took)
        done += 1

    log.info("Pipeline finished in %.0fs: %d run, %d skipped%s", time.time() - t0, done, len(skipped),
             f" ({', '.join(skipped)})" if skipped else "")


if __name__ == "__main__":
    main()

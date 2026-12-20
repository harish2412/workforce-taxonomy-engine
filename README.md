# Workforce Taxonomy Engine

The Workforce Taxonomy Engine turns 400 real job postings into two connected taxonomies, one of skills and one of tasks, and uses them to answer a planning question. Given a business initiative, what work does it involve and which skills does that work need? Every answer is backed by quotes from the postings, and the engine says plainly when an initiative falls outside what the postings cover.

This is a team capstone project for the Taxonomy of Work course at Northeastern University (Skill Taxonomy track).

![Initiative planner](docs/images/planner.png)

## Contents

- [What it does](#what-it-does)
- [Results](#results)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Reproducing the pipeline](#reproducing-the-pipeline)
- [Repository layout](#repository-layout)
- [Data](#data)
- [Backend](#backend)
- [Evaluation](#evaluation)
- [Limitations](#limitations)
- [Future work](#future-work)
- [Team](#team)

## What it does

1. **Extracts** every skill and every duty from each posting, each with the exact words it came from.
2. **Clusters** them into skill and task topics and organises both into groups and domains. The final taxonomies have 129 skill topics and 70 task topics.
3. **Checks** the taxonomies against public standards, ESCO for skills and O*NET for tasks.
4. **Links** tasks to skills by meaning and by how often they appear in the same postings.
5. **Plans** an initiative. It finds the matching tasks, the skills those tasks need, the posting evidence behind each one, and a coverage status of supported, partial or out of scope.
6. **Serves** everything from a Supabase database to a Next.js frontend.

## Results

| Measure | Value | Source |
|---|---|---|
| Skill statements with a close ESCO match | 93.8% (Rule + NLP statements 87.9%) | `outputs/skill_leiden/esco_eval_leiden.csv` |
| Duty statements with a close O*NET task | 83.7% | `outputs/eval/task_onet_summary.csv` |
| Clustering stability, Leiden vs k-means (tasks) | 0.612 vs 0.423 | `outputs/eval/clustering_method_comparison.csv` |
| Clustering stability, Leiden vs k-means (skills) | 0.683 vs 0.425 | `outputs/eval/clustering_method_comparison.csv` |
| Extracted duties judged real by a person | 34 of 37 (91.9%) | `outputs/eval/human_review_summary.md` |
| Quotes found word for word in their posting | 100% of 9,761 | `outputs/eval/grounding_report.txt` |
| Skill extractor F1 on the golden set, Gemini v3 vs Rule + NLP | 0.967 vs 0.871 | `outputs/eval/extractor_comparison_semantic.csv` |
| Gold set, right task in the top five | 100% of 30 | `outputs/eval/gold_eval_summary.csv` |
| Test set, in scope vs out of scope called correctly | 86.7% of 30 | `outputs/eval/test_queries_report.txt` |
| Junior vs senior from skills alone | 0.797 accuracy | `outputs/seniority/summary.csv` |

## How it works

```mermaid
flowchart LR
    P["400 LinkedIn postings<br/>19 job families"] --> SE["Skill extraction<br/>Gemini v3"]
    P --> TE["Duty extraction<br/>Claude Opus 5.5<br/>checked by Claude Sonnet 5.5"]
    SE --> SS["4,281 unique<br/>skill statements"]
    TE --> TS["5,480 duty<br/>statements"]
    SS --> EM["Embeddings<br/>Qwen3-Embedding-8B"]
    TS --> EM
    EM --> LS["Leiden clustering<br/>topic count from a stability sweep"]
    LS --> NH["Naming and hierarchy<br/>Claude Opus 5.5<br/>reviewed by Claude Fable 5.2"]
    NH --> SK["Skill taxonomy<br/>129 topics, 30 groups, 7 domains"]
    NH --> TK["Task taxonomy<br/>70 topics, 21 groups, 7 domains"]
    SK --> ESCO["ESCO check"]
    TK --> ONET["O*NET check"]
    SK --> MAP["Task to skill links<br/>similarity plus shared postings"]
    TK --> MAP
    MAP --> ENG["Initiative engine"]
```

### Extraction

Gemini v3 reads each posting and returns every skill-like item with a verbatim quote, the section it came from and whether it is required or preferred. Claude Opus 5.5 does the same for duties, and Claude Sonnet 5.5 checks each duty and lists any the first pass missed. Every quote is searched for in the posting before it is kept. Rule + NLP was the original skill extractor. Gemini v3 scored clearly higher on a hand-labelled set of 100 postings, so the taxonomies were rebuilt on its output, and the Rule + NLP version is kept as an ablation.

### Clustering and the topic count

Statements are embedded with Qwen3-Embedding-8B and grouped with Leiden on a 10 nearest neighbour graph. For every candidate size from 20 to 200 topics the sweep measures stability, the agreement with re-runs on random 80% subsets, and persistence, the share of topics that reappear. The chosen size is the smallest one whose score is within one standard deviation of the best, so a difference smaller than run-to-run noise never makes the taxonomy bigger.

![Leiden sweeps](docs/images/leiden_sweeps.png)

### Naming and hierarchy

Claude Opus 5.5 names every topic, rates how clean it is, and groups the topics into groups and domains. The skill sweep chose 130 topics. One of them held 75 statements that were mostly stray product names and acronyms with no shared skill, so it was rated noise and left out. That leaves 129 skill topics in the final taxonomy. Claude Fable 5.2 then reviews each group on its own and can move a topic, call a group mixed or suggest a better name. A team member then checked the 27 names and 7 groups the models flagged (see [Human review](#human-review)).

### Linking tasks and skills

Both taxonomies come from the same 400 postings, so a task and a skill can be linked by evidence and not only by meaning.

| Score | Formula |
|---|---|
| Task to skill affinity | 0.5 × embedding similarity + 0.5 × shared posting overlap (Jaccard, rescaled) |
| Skill score for an initiative | 0.75 × direct similarity + 0.25 × similarity through the matched tasks |

### Planning an initiative

```mermaid
flowchart TD
    I["Initiative text"] --> Q["Embed the text"]
    Q --> T["Top 5 task topics"]
    T --> S["Top 8 skill topics<br/>direct and via the tasks"]
    T --> C{"How many of the top 5 tasks<br/>score at least 0.609?"}
    C -->|"two or more"| SUP["Supported"]
    C -->|"one"| PAR["Partial"]
    C -->|"none"| OUT["Out of scope"]
    S --> E["Evidence quotes<br/>from the postings"]
    T --> E
```

The threshold of 0.609 is the 5th percentile of the best task score across the 30 gold initiatives.

## Quick start

The frontend runs on any laptop. It needs Node 20.9 or newer and no GPU.

```bash
cd frontend
npm install
npm run build && npm start
```

Open http://localhost:3000. With no settings it runs offline on the data snapshot in `frontend/public/data/`. To load full initiative plans from the database, create `frontend/.env.local` with the project URL and the publishable key.

```bash
NEXT_PUBLIC_SUPABASE_URL=https://wwkladdsnafekqtyepuf.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<publishable key>
```

| Page | What it shows |
|---|---|
| `/` | Corpus stats, the pipeline and a taxonomy network |
| `/planner` | Initiative planner with tasks, skills, evidence and coverage status |
| `/taxonomy` | Skill and task taxonomies as a sunburst or a table |
| `/insights` | Semantic map, task to skill relationships and workforce profiles |
| `/postings` | All 400 postings with their extracted skills and duties highlighted |
| `/evaluation` | Every evaluation with method notes and limitations |
| `/present` | Guided demo in 5 or 10 minute sequences (`?seq=5`, `?seq=10`) |

To plan new text typed into the planner, connect the frontend to the Explorer GPU as described in [Live plans from the Explorer GPU](#live-plans-from-the-explorer-gpu).

More detail is in [frontend/README.md](frontend/README.md).

## Reproducing the pipeline

Python setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm    # only for the Rule + NLP ablation
cp .env.example .env    # add GEMINI_API_KEY and ANTHROPIC_API_KEY
```

### One command

```bash
python run_pipeline.py
```

This runs every step from the reviewed taxonomies onwards: it applies the human review, exports both taxonomies, re-runs every evaluation and rebuilds the database files, the frontend snapshot and the token report. It makes no LLM calls and needs no GPU. A normal run takes about 11 minutes on a laptop, most of it the Leiden vs k-means comparison.

| Option | What it does |
|---|---|
| `--list` | Shows every step, its stage and what it needs |
| `--dry-run` | Prints the commands without running them |
| `--from gold` | Starts at a step |
| `--only esco,onet` | Runs only the named steps |
| `--full` | Also runs extraction, embeddings, the Leiden sweeps, naming and hierarchy from the raw postings |
| `--skip-gpu` | Skips GPU steps even when a GPU is visible |

GPU steps run only on a node with a CUDA GPU, such as an Explorer GPU node. Elsewhere they are skipped and the saved embeddings in the repo are used. Steps whose input is too large for git (the ESCO and O*NET embeddings) are skipped with the command that rebuilds it. Each step is logged with its time to `outputs/logs/pipeline.log`, and the run stops at the first step that fails.

`--full` rewrites the review sheets in `outputs/review/` during naming and hierarchy. It copies them to `outputs/review/backup_<time>/` first, and the human review then has to be redone. Every LLM answer is cached in `outputs/llm_cache`, so a full run with unchanged prompts makes no new paid calls.

### The steps

To run the steps one at a time, use the table below. Two of them are not in `run_pipeline.py`: the Rule + NLP ablation (step 15), which rebuilds the comparison taxonomy, and the Supabase load (step 17), which needs the secret key. Steps marked GPU ran on a Northeastern Explorer H200 node.

| Step | Command | GPU |
|---|---|---|
| 1. Skill extraction | `python src/gemini_extraction.py --variant v3` | |
| 2. Unique skill statements and embeddings | `python src/build_gemini_statements.py --embed` | GPU |
| 3. Duty extraction and check | `python src/task_extraction.py` | |
| 4. Duty embeddings | `python src/task_taxonomy.py embed` | GPU |
| 5. Leiden sweeps | `python src/leiden_sweep.py --side task` and `--side skill_gemini` | |
| 6. Naming and hierarchy | `python src/task_taxonomy.py name`, then `hierarchy`, `apply-check`, `export` | |
| 7. Same for skills | `python src/skill_taxonomy.py name`, then `hierarchy`, `apply-check`, `export` | |
| 8. ESCO check | `python src/evaluate_esco.py --labels data/processed/skill_leiden_labels.npy --topics outputs/skill_leiden/topics.csv --emb data/processed/gemini_embeddings.npy --statements data/processed/gemini_unique_statements.csv --tag leiden` | |
| 9. O*NET check | `python src/evaluate_onet.py` | |
| 10. Task to skill links | `python src/cooccurrence.py --direct` | |
| 11. Seniority and mobility | `python src/seniority.py`, `python src/internal_mobility.py` | |
| 12. Gold set | `python src/remap_gold.py --side task --old outputs/archive/own_tasks_k60`, `--side skill`, each with `--apply`, then `python src/evaluate_gold.py --compare --cooc` | |
| 13. Grounding and test set | `python src/verify_grounding.py`, `python src/evaluate_test_queries.py` | |
| 14. Leiden vs k-means | `python src/compare_clustering.py --side task` and `--side skill_gemini` | |
| 15. Rule + NLP ablation | `python src/leiden_sweep.py --side skill --choose-only`, `python src/skill_taxonomy.py ablation-topics --source rulenlp` | |
| 16. Cache demo text | `python src/precompute.py --embed` | GPU |
| 17. Database export | `python src/export_supabase.py --dump`, run `supabase/schema.sql`, then `--load` | |
| 18. Frontend snapshot | `cd frontend && npm run data:prepare` | |
| 19. Token report | `python src/token_report.py` | |

`config.yaml` points every step at the current files. The earlier Rule + NLP skill setup is described in [docs/sprint2_rule_nlp/](docs/sprint2_rule_nlp/). Every prompt and the model that runs it is listed in [docs/PROMPT_LOG.md](docs/PROMPT_LOG.md).

## Repository layout

```
├── run_pipeline.py          # runs the whole pipeline with one command
├── config.yaml              # paths and engine settings used by every step
├── src/                     # pipeline, evaluation and backend scripts
│   ├── gemini_extraction.py, task_extraction.py      # extraction
│   ├── leiden_sweep.py, task_taxonomy.py, skill_taxonomy.py   # clustering, naming, hierarchy
│   ├── initiative_engine.py, cooccurrence.py         # planning and task to skill links
│   ├── evaluate_*.py, verify_grounding.py            # evaluation
│   ├── export_supabase.py, api.py                    # database export and live API
│   └── llm.py, token_report.py                       # LLM wrapper with cache and token log
├── prompts/                 # every prompt the pipeline sends
├── data/
│   ├── raw/                 # 400 sample postings
│   ├── processed/           # statements, embeddings, labels
│   ├── own_tasks/           # final task taxonomy and statements
│   ├── esco/, onet/         # reference standards
│   ├── golden_set/          # 100 hand-labelled postings
│   └── eval/                # 30 held-out test initiatives
├── outputs/
│   ├── skill_leiden/        # final skill taxonomy, hierarchy, ESCO results
│   ├── own_tasks/           # task hierarchy, O*NET results, task to skill mapping
│   ├── eval/                # every evaluation table and report
│   ├── seniority/           # seniority model and mobility results
│   ├── review/              # human review sheets with the answers filled in
│   └── supabase/            # column list for the database
├── supabase/schema.sql      # database schema, generated from the data
├── frontend/                # Next.js app
├── docs/                    # prompt log, earlier sprint material, README images
└── tests/
```

## Data

| Source | What | Location |
|---|---|---|
| LinkedIn job postings | 400 postings across 19 job families, 21 to 22 each | `data/raw/sample_postings.csv` |
| ESCO | About 13,960 skills and their hierarchy | `data/esco/` |
| O*NET 31.0 | Task statements and work activities | `data/onet/` |
| Golden set | 100 postings with hand-checked skill lists | `data/golden_set/` |
| Test initiatives | 30 initiatives labelled supported, partial or out of scope before the run | `data/eval/test_queries.csv` |

Large files that are not in git, such as the ESCO and O*NET embeddings, are rebuilt by `src/embed_esco.py` and `python src/evaluate_onet.py --embed`.

## Backend

```mermaid
flowchart LR
    X["Explorer GPU<br/>embeddings and clustering"] --> O["outputs/ and data/<br/>in the repo"]
    O --> D["export_supabase.py --dump"]
    D --> SB[("Supabase<br/>20 read-only tables")]
    O --> SN["Frontend snapshot<br/>frontend/public/data"]
    SB --> FE["Next.js frontend"]
    SN --> FE
    API["src/api.py on a GPU node<br/>live plans, optional"] -.-> FE
```

The database holds both taxonomies, the hierarchy, the task to skill mapping, all 400 postings with their quotes, ready-made plans for 67 initiatives, and every evaluation table. The frontend reads it with the publishable key, which allows reads only. The schema is in `supabase/schema.sql` and every column is listed with its type in `outputs/supabase/columns.csv`.

### Live plans from the Explorer GPU

Without the live API the planner answers the 67 stored initiatives. With `src/api.py` running on an Explorer GPU node, it plans any text you type. The browser never talks to Explorer directly. The Next.js server calls `LIVE_API_URL`, which points at an SSH tunnel through the login node.

```mermaid
flowchart LR
    B["Browser"] --> N["Next.js server<br/>on your laptop"]
    N -->|"LIVE_API_URL<br/>localhost:8765"| T["SSH tunnel"]
    T --> L["Explorer login node"]
    L --> G["GPU node<br/>src/api.py with Qwen3-Embedding-8B"]
```

You need three terminal windows, one on Explorer and two on your laptop.

1. **Explorer.** Start a tmux session so the API keeps running if the connection drops, then ask for a GPU node.

   ```bash
   tmux new -s api
   srun -p gpu --gres=gpu:1 --mem=64G --time=04:00:00 --pty bash
   ```

   Note the node name in the new prompt, for example `d4054`.

2. **Explorer, on the GPU node.** Activate the environment used for the embedding steps, install the API packages once, and start the API.

   ```bash
   cd ~/Workforce-Taxonomy-Engine
   conda activate wte
   pip install fastapi uvicorn
   uvicorn src.api:app --host 0.0.0.0 --port 8765
   ```

   Wait for `Uvicorn running on http://0.0.0.0:8765`, then press Ctrl + B and D to leave tmux without stopping it.

3. **Laptop, new terminal.** Open the tunnel with your Explorer username, your SSH key and the node name from step 1. It prints nothing while it works. Leave it open.

   ```bash
   ssh -i ~/.ssh/<your Explorer key> -N -L 8765:<gpu node>:8765 <username>@login.explorer.northeastern.edu
   ```

   If your `~/.ssh/config` has a host entry for Explorer, use that name in place of the key and address.

4. **Laptop, another terminal.** Check the API answers. `gpu` must be `true`.

   ```bash
   curl localhost:8765/health
   ```

5. **Laptop.** Add these lines to `frontend/.env.local` once, then build and start the frontend.

   ```bash
   LIVE_API_URL=http://localhost:8765
   LIVE_API_AUTOCHECK=true
   LIVE_API_TIMEOUT_MS=120000
   ```

The Data sources menu in the top bar then shows "Inference ready" for the live inference API, and the planner answers any text you type. The first plan takes a minute or two while the model loads. Later plans take a few seconds. The frontend always sends `use_llm: false`, so a live plan makes no paid LLM calls.

If the API or the tunnel is not running, the menu shows "Unreachable" and the planner falls back to the 67 stored initiatives, so the lines in `.env.local` can stay. A GPU session lasts four hours, so start it shortly before a demo. When you are done, stop uvicorn with Ctrl + C, type `exit` to release the GPU, and close the tunnel.

| Endpoint | What it does |
|---|---|
| `GET /health` | Returns task and skill counts, the status threshold and whether a GPU is visible |
| `POST /plan` | Takes `{"initiative": "...", "use_llm": false}` and returns the same plan shape as the stored examples |

Each new text is embedded once and its vector is cached in `data/processed/query_cache.npz` under a hash of the text. Discard that change with `git checkout -- data/processed/query_cache.npz` unless you want to keep it.

## Evaluation

### Extraction

| Extractor | F1 on the golden set |
|---|---|
| Gemini v3 | 0.967 |
| Rule + NLP | 0.871 |

The automated check of the duty extraction gives precision 0.978 and recall 0.975 (`outputs/eval/task_extraction_quality.txt`). A person judged 34 of 37 sampled duties to be real duties (91.9%).

### The ablation

| Measure | Rule + NLP statements | Gemini v3 statements |
|---|---|---|
| ESCO coverage, similarity 0.7 or higher | 87.9% | 93.8% |
| ESCO coverage, similarity 0.8 or higher | 37.0% | 55.2% |
| ESCO purity, top level (shuffled baseline) | 47.8% (24.9%) | 48.5% (23.6%) |

Both sides use Leiden with the same rule. Coverage went up and purity stayed the same, so the gain comes from the extractor and not from the clustering.

![ESCO ablation](docs/images/esco_ablation.png)

### Leiden vs k-means

Each method was re-run on five random 80% subsets at the same topic count. Leiden topics come back far more consistently.

![Leiden vs k-means](docs/images/leiden_vs_kmeans.png)

### Gold set and test set

| Gold set (30 initiatives) | Value |
|---|---|
| Right task in the top five | 1.000 |
| Task recall in the top three | 0.867 |
| An expected skill in the top three | 0.800 |

| Held-out test set (30 initiatives) | Value |
|---|---|
| Three-way status correct | 73.3% |
| In scope vs out of scope correct | 86.7% |
| Out of scope caught | 8 of 10 |
| Partial cases correct | 2 of 8 |

![Test set confusion matrix](docs/images/test_confusion.png)

### Human review

One team member reviewed the outputs the models were least sure of. The answers are in `outputs/review/` and the summary in `outputs/eval/human_review_summary.md`.

| What was reviewed | Rows | Result |
|---|---|---|
| Gold set expected tasks | 30 | 30 confirmed |
| Gold set expected skills | 30 | 30 confirmed |
| Topic names flagged by the AI pre-review | 27 | 27 accepted |
| Groups called mixed by the second model | 7 groups, 19 topics | 1 topic moved |
| Sampled duties | 37 | 34 real duties (91.9%) |

No gold label changed, so the gold set results and the 0.609 threshold are the same as before the review.

### Seniority

| Model | Accuracy |
|---|---|
| Skills only, junior vs senior | 0.797 |
| Skills only, three bands | 0.501 |
| Title keywords, three bands | 0.692 |
| Majority class, three bands | 0.349 |

## Limitations

- Partly covered initiatives are the weak spot (2 of 8 correct on the test set). The status rule counts how many of the top 5 tasks clear the threshold, and broad task topics let generic work such as scheduling or customer service match parts of almost any initiative, so partial cases tend to be called supported.
- One person did the human review, so there is no agreement score. The 173 topic names the model rated good were not checked by a person.
- Some groups stay broad after the review, such as "Education, outreach and fundraising" and "Facilities, equipment and kitchens", and a few skill topics are grouped by a shared word such as "preparation" or "review".
- Internal mobility compares about six junior and six senior postings per family, so treat it as examples.
- 400 postings is a sample. Some work, such as anaesthesia or military administration, has no postings at all.
- Live plans for new text need a GPU job and an SSH tunnel. Without them the planner falls back to the 67 stored initiatives.

## Future work

- A second reviewer for the gold set and topic names, to measure agreement
- O*NET as a prior when naming task topics
- A larger posting sample for the mobility analysis
- Splitting initiatives into sub-tasks before matching, and labelling a fresh set of partial cases to tune the status rule on

## LLM use

| Role in the pipeline | Model |
|---|---|
| Skill extraction | Gemini 3.5 Flash-Lite |
| Duty extraction | Claude Opus 5.5 |
| Duty check | Claude Sonnet 5.5 |
| Topic naming and hierarchy | Claude Opus 5.5 |
| Hierarchy review | Claude Fable 5.2 |
| Embeddings | Qwen3-Embedding-8B, run locally |

Across the project the pipeline made 2,024 API calls using 5,389,906 tokens. The breakdown by stage is in `outputs/eval/token_usage_summary.md`.

## Team

| Name | GitHub |
|---|---|
| Harish Padmanabhan | [harish2412](https://github.com/harish2412) |
| Harrish Ebi Francis | [Harrishebifrancis](https://github.com/Harrishebifrancis) |
| Shivakumar Hassan Lokesh | [shivakumar-hassan-lokesh](https://github.com/shivakumar-hassan-lokesh) |
| Stephy Romichan | [Stephy-Romichan](https://github.com/Stephy-Romichan) |

ESCO is published by the European Commission and O*NET by the US Department of Labor. Clustering uses the Leiden algorithm of Traag, Waltman and van Eck (2019).

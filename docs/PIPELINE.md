# Pipeline and run order

Everything below runs from the repo root. GPU steps run on an Explorer GPU node (`conda activate wte`);
everything else runs on any machine. LLM steps read their API keys from `.env` or the shell; every answer is
cached in `outputs/llm_cache`, so re-runs cost nothing.

## Skill side (Section B)

| Step | Command | GPU | Output |
| --- | --- | --- | --- |
| Rule + NLP v2.1 extraction (Sprint 2) | Sprint 2 extraction code | no | `data/extracted/skill_statements_sample.csv` |
| Clean and dedupe statements | `python src/clean_statements.py`, `python src/clean_unique_statements.py` | no | `data/processed/unique_statements_cleaned.csv` |
| Embeddings | `python src/embed.py` | yes | `data/processed/embeddings.npy` |
| k sweep and stability | `python src/k_sweep.py`, `python src/analyze_k_sweep.py`, `python src/stability.py` | no | k = 100 |
| Clustering, refinement, naming | `python src/cluster.py`, `python src/refine_clusters.py`, `python src/name_clusters.py`, `python src/build_final_skill_csv.py` | no | `outputs/skill_taxonomy_k100_final.csv` (107 topics) |
| Hierarchy | `python src/build_hierarchy.py`, then `python src/rebuild_hierarchy.py` (LLM rebuild) and the hand edits | no | `outputs/topics/hierarchy_k100_v2_final.csv` |
| ESCO evaluation | `python src/embed_esco.py` then `python src/evaluate_esco.py` | embed only | `outputs/topics/esco_eval_k100.csv` (89.7% coverage) |
| LLM extraction (v3) on the 400 postings | `python src/gemini_extraction.py --source sample --variant v3 --model gemini-3.5-flash-lite` | no | `data/extracted/skill_statements_gemini.csv` |
| Place LLM skills in topics | `python src/gemini_extraction.py --map-topics` | yes | same file, topic column |
| Extractor comparison | `python src/compare_extractors.py` (lexical), `--semantic` (GPU) | semantic only | `outputs/eval/extractor_comparison*.csv` |
| Seniority | `python src/seniority.py`, `python src/internal_mobility.py` | no | `outputs/seniority/` |

## Task side (same corpus: our own 400 postings)

| Step | Command | GPU | Output |
| --- | --- | --- | --- |
| 1. Extraction + verification | `python src/task_extraction.py` (Claude Opus extracts, Sonnet verifies) | no | `data/extracted/task_statements_own.csv`, `outputs/eval/task_extraction_quality.txt` |
| 2. Embeddings | `python src/task_taxonomy.py embed` | yes | `data/processed/own_task_embeddings.npy` |
| 3. k sweep and clustering | `python src/task_taxonomy.py sweep`, then `cluster` | no | `outputs/own_tasks/k_sweep_results.csv` (k = 60) |
| 3b. Method comparison | `python src/compare_clustering.py --side task` (and `--side skill`) | no | `outputs/eval/clustering_method_comparison.csv` |
| 3c. Build on Leiden | `python src/task_taxonomy.py use-leiden` | no | `outputs/own_tasks/chosen_k.json` |
| 4. Naming and ratings | `python src/task_taxonomy.py name` | no | `outputs/own_tasks/task_topics.csv` |
| 5. Hierarchy + human check | `python src/task_taxonomy.py hierarchy`, fill `outputs/review/task_hierarchy_check.csv`, then `apply-check` | no | `outputs/own_tasks/task_hierarchy.csv` |
| Engine inputs | `python src/task_taxonomy.py export` | no | `data/own_tasks/` |
| 6. O*NET evaluation | `python src/evaluate_onet.py --embed` (once), then `python src/evaluate_onet.py` | embed only | `outputs/eval/task_onet_report.txt` |
| 7. Co-occurrence and mapping | `python src/cooccurrence.py --direct` | no | `outputs/own_tasks/task_skill_mapping.csv` |
| 8. Gold set | `python src/remap_gold_tasks.py`, review, `--apply`, then `python src/evaluate_gold.py --compare --cooc` | no | `outputs/eval/gold_eval_summary_own_tasks.csv` |

`config.yaml` points the engine at the same-corpus tasks; `config_section_a_tasks.yaml` holds the Section A
(Team 2) setup, kept as the documented cross-corpus result.

## Leiden rebuild (Dec 9 addendum: Leiden primary on both sides)

Task side first, then skills. The previous versions stay as fallbacks: the 60-topic task taxonomy is archived to
`outputs/archive/own_tasks_k60/`, and the k-means skill taxonomy files are left in place.

| Step | Task side | Skill side |
| --- | --- | --- |
| Archive the current version | `python src/task_taxonomy.py archive --archive-name k60` | not needed (new files go to `outputs/skill_leiden/`) |
| Resolution sweep (20 to 200 topics) | `python src/leiden_sweep.py --side task` | `python src/leiden_sweep.py --side skill` |
| Naming and ratings (+ names review sheet) | `python src/task_taxonomy.py name` | `python src/skill_taxonomy.py name` |
| Hierarchy: Opus proposes reusing earlier names, Fable reviews | `python src/task_taxonomy.py hierarchy` | `python src/skill_taxonomy.py hierarchy` |
| Human checks, then apply | `outputs/review/task_topic_names_check.csv`, `task_hierarchy_check.csv`, then `apply-check` | `outputs/review/skill_topic_names_check.csv`, `skill_hierarchy_check.csv`, then `apply-check` |
| Export engine inputs | `python src/task_taxonomy.py export` | `python src/skill_taxonomy.py export` (prints the config lines) |
| Reference evaluation | `python src/evaluate_onet.py` | `python src/evaluate_esco.py --labels data/processed/skill_leiden_labels.npy --topics outputs/skill_leiden/topics.csv --tag leiden` |
| Downstream | `python src/cooccurrence.py --direct --weight 0.5` | `python src/seniority.py`, `python src/internal_mobility.py`, `python src/gemini_extraction.py --map-topics`, then `cooccurrence.py --direct --weight 0.5` again |
| Gold set, by member overlap | `python src/remap_gold.py --side task --old outputs/archive/own_tasks_k60`, review, `--apply` | `python src/remap_gold.py --side skill`, review, `--apply` |
| Evaluation | point `gold_set.csv` at `outputs/gold_set_leiden.csv`, then `python src/evaluate_gold.py --compare --cooc` | same |
| Checks | `python src/verify_grounding.py`, `python src/evaluate_test_queries.py` | same |
| Supabase | `python src/export_supabase.py --dump`, then `--load` (docs/SUPABASE.md) | |

## Checks and reporting

| Check | Command | GPU | Output |
| --- | --- | --- | --- |
| Grounding: every evidence quote is in its posting | `python src/verify_grounding.py` | no | `outputs/eval/grounding_report.txt` |
| Test queries: supported / partial / out of scope | `python src/evaluate_test_queries.py --embed` (once), then without the flag | embed only | `outputs/eval/test_queries_report.txt` |
| Token counts for the sprint reports | `python src/token_report.py` | no | `outputs/eval/token_usage_summary.md` |
| Unit tests | `python tests/test_task_pipeline.py`, `python tests/test_gemini_extraction.py` | no | |

## Demo

`streamlit run app.py`. It runs without a GPU on cached initiative embeddings (`data/processed/query_cache.npz`);
typing a new initiative needs the GPU. Evidence shows the verbatim posting quote, the posting and company, and
"quote verified in posting" once `verify_grounding.py` has run.

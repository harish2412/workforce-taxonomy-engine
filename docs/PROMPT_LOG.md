# Prompt log (LLM steps in the pipeline)

Every LLM prompt the pipeline sends is a file under `prompts/`; every answer is cached in `outputs/llm_cache`
(keyed on provider, model, system text, prompt and schema) and every API call is logged with its token counts in
`outputs/logs/token_usage.csv` (`python src/token_report.py` summarises it). Re-running a step with an unchanged
prompt costs nothing. Add a row whenever a prompt changes.

| Phase | Prompt file | Model(s) | Used by | What it asks | Notes |
| --- | --- | --- | --- | --- | --- |
| Sprint 2: skill extraction (LLM baseline) | `prompts/skill_extraction_prompt.txt` | Gemini Flash-Lite | `src/gemini_extraction.py --variant sprint2` | list skills in a posting | baseline in the extractor comparison |
| Skill extraction v3 (final) | `prompts/skill_extraction_v3.txt` | Gemini 3.5 Flash-Lite | `src/gemini_extraction.py --variant v3` | every skill-like item with a verbatim quote, type, section, level, category | quotes checked against the posting; won the comparison (semantic F1 0.967) |
| Skill extraction, skills-only variant | `prompts/skill_extraction_structured.txt` | Gemini 3.5 Flash-Lite | `--variant strict` | skills only, no other types | higher precision, lower recall (F1 0.902) |
| Task extraction | `prompts/task_extraction.txt` | Claude Opus 5.5 | `src/task_extraction.py` | every duty-like item as a short imperative task with a verbatim quote, type, section, confidence | 400 postings, 5,601 kept |
| Task verification | `prompts/task_verification.txt` | Claude Sonnet 5.5 (Opus as fallback for 3 postings) | `src/task_extraction.py` | judge each task (duty / skill / requirement / unsupported / other), list missed duties | automated precision 0.978, recall 0.975 |
| Task topic naming | `prompts/task_topic_naming.txt` | Claude Opus 5.5 | `src/task_taxonomy.py name` | name, description, quality rating per cluster | |
| Task hierarchy | `prompts/task_hierarchy.txt` | Claude Opus 5.5 | `src/task_taxonomy.py hierarchy` | domains and groups over the leaf topics, reusing earlier names where they fit | Leiden rebuild adds the earlier names (rule 6) |
| Skill topic naming | `prompts/skill_topic_naming.txt` | Claude Opus 5.5 | `src/skill_taxonomy.py name` | name, description, quality, skill vs requirement | Leiden rebuild |
| Skill hierarchy | `prompts/skill_hierarchy.txt` | Claude Opus 5.5 | `src/skill_taxonomy.py hierarchy` | domains and groups, requirement topics in one domain, reusing the k-means names where they fit | Leiden rebuild |
| Hierarchy review (both sides) | `prompts/hierarchy_review.txt` | Claude Fable 5.2 | `src/hierarchy_review.py` | independent second opinion: coherent or mixed per group, moves of clearly misplaced leaves, misleading names | second model of the two-model process |
| Sprint 6: skill hierarchy rebuild and judge (k-means taxonomy) | `prompts/hierarchy_rebuild.txt`, `prompts/hierarchy_judge.txt` | Claude Opus 5.5, Claude Fable 5.2 | `src/rebuild_hierarchy.py` | rebuilt hierarchy for the 107 k-means topics; per-node coherence review | fallback taxonomy |
| Initiative decomposition (demo) | `prompts/decompose_initiative.txt` | Gemini Flash-Lite, Claude Opus 5.5 | `src/initiative_engine.py`, `src/precompute.py` | break an initiative into up to 6 task phrases | optional; gold-set results reported with and without it |

## Human checks that go with the prompts

| Check | Sheet |
| --- | --- |
| Task extraction spot-check (10 postings) | `outputs/review/task_extraction_spotcheck_10.csv` |
| Topic names and ratings | `outputs/review/task_topic_names_check.csv`, `outputs/review/skill_topic_names_check.csv` |
| Hierarchy placements | `outputs/review/task_hierarchy_check.csv`, `outputs/review/skill_hierarchy_check.csv` |
| Gold-set remaps | `outputs/review/gold_remap_task.csv`, `outputs/review/gold_remap_skill.csv` |
| Test query labels | `data/eval/test_queries.csv` |

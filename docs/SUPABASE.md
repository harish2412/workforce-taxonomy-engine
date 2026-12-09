# Supabase backend for the React demo

The React demo reads finished results from Supabase and never needs a GPU. Computing results still happens on
Explorer; `src/export_supabase.py` writes them into Supabase once per taxonomy version.

| Mode | What works | Needs |
| --- | --- | --- |
| Without GPU (default, any laptop) | Every ready-made initiative (demo, gold set, test set), the task and skill taxonomies, the task-skill map, headline metrics | Supabase URL + anon key in the frontend |
| With GPU (optional) | Additionally: any typed initiative, answered live | `src/api.py` running on an Explorer GPU node + an SSH tunnel |

The frontend calls `GET {LIVE_API}/health` on load. If it answers, show the free-text box; if not, show only the
example picker. Never show a text box that cannot answer.

## One-time setup (Harrish)

1. Create a free project at supabase.com (any region near Boston). Wait for it to finish provisioning.
2. Dashboard → SQL Editor → New query → paste `supabase/schema.sql` → Run. This creates 6 tables with read-only
   public access (row-level security on, SELECT only for the anon role).
3. Dashboard → Project Settings → API. Copy:
   - **Project URL**: safe to share with the frontend.
   - **anon public key**: safe to share with the frontend (it can only read these tables).
   - **service_role key**: full admin access. Never paste it into the frontend, a file in the repo, a chat or a
     commit. Use it only as a shell variable on Explorer when loading.

## Loading the data (after the taxonomy is final)

On Explorer, in the project environment:

```bash
python src/export_supabase.py --dump        # writes outputs/supabase/*.json from the current config.yaml
read -s SUPABASE_SERVICE_ROLE_KEY && export SUPABASE_SERVICE_ROLE_KEY
export SUPABASE_URL="https://<project>.supabase.co"
pip install requests                        # if missing
python src/export_supabase.py --load        # replaces every row
```

Every initiative shown must have a cached embedding; `--dump` lists any it skipped. Re-run `--dump` and `--load`
whenever the taxonomy, the config or the gold set changes.

## Tables

| Table | One row per | Main columns |
| --- | --- | --- |
| `skill_topics` | skill topic | id, name, description, group_name, domain, status, is_requirement, size, esco_nearest |
| `task_topics` | task topic | id (e.g. OT007), name, description, group_name, domain, status, size, postings, job_families, example_1..3 |
| `task_skill_mapping` | task × top-10 skill | task_id, skill_id, semantic, cooccurrence, shared_postings, affinity, rank |
| `examples` | ready-made initiative | id, initiative, source, status (supported / partial / out_of_scope), weak_match, top_task_score, phrases, tasks (JSON), skills (JSON), seniority (JSON) |
| `metrics` | headline number | key, value, label, section |
| `meta` | build fact | key, value (built_at, taxonomy files, cooc_weight, weak_threshold) |

Each task and skill in `examples.tasks` / `examples.skills` carries `evidence`: a list of
`{quote or text, posting_title, agency, posting_id, grounded}`. `grounded: true` means the quote was re-found in
the raw posting (`src/verify_grounding.py`).

## Frontend (Shivkumar)

```js
import { createClient } from "@supabase/supabase-js";
const supabase = createClient(import.meta.env.VITE_SUPABASE_URL, import.meta.env.VITE_SUPABASE_ANON_KEY);

const { data: examples } = await supabase.from("examples").select("id, initiative, source, status").order("id");
const { data: one } = await supabase.from("examples").select("*").eq("id", "G01").single();
const { data: skills } = await supabase.from("skill_topics").select("*").eq("is_requirement", false);
const { data: links } = await supabase.from("task_skill_mapping").select("*").eq("task_id", "OT007").order("rank");

// live mode, optional
const live = await fetch(`${import.meta.env.VITE_LIVE_API}/health`).then(r => r.ok).catch(() => false);
// if live: POST `${VITE_LIVE_API}/plan` with {"initiative": text} returns the same shape as an examples row
```

Put `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` and (optionally) `VITE_LIVE_API=http://localhost:8000` in the
frontend's `.env.local`, which must be gitignored.

## Live mode on presentation day (optional)

```bash
# Explorer GPU node
pip install fastapi uvicorn
uvicorn src.api:app --host 0.0.0.0 --port 8000
# presenting laptop
ssh -N -L 8000:d4055:8000 explorer-login     # use the node name the GPU job got
```

If the tunnel or node is down, the frontend falls back to examples on its own. The Streamlit app stays the
fallback demo until the React + Supabase version has been tested end to end.

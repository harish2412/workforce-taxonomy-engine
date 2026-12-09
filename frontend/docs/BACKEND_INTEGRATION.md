# Backend integration

The frontend never adds or changes backend code. It can call two existing services, each optional, each read-only and each server-side only.

## 1. FastAPI service (`src/api.py`)

The contract below was verified by reading `src/api.py` and `src/initiative_engine.py`; it has not been exercised against a running server here, because no GPU was available.

### Requirements

- `src/api.py` loads Qwen3-Embedding-8B and embeds each initiative on a **CUDA GPU**. On a CPU-only machine it cannot serve `/plan`.
- Typical setup: run `uvicorn src.api:app` on the GPU node, tunnel it locally (`ssh -L 8000:localhost:8000 …`), then set `LIVE_API_URL=http://localhost:8000`.

### Environment

| Variable | Default | Meaning |
|---|---|---|
| `LIVE_API_URL` | unset | Base URL of the service. **Server-side only.** It is never sent to the browser and never bundled. |
| `LIVE_API_AUTOCHECK` | `false` | When `true`, the topbar probes `GET /health` on page load. Otherwise it probes only when you click "Check now". |
| `LIVE_API_TIMEOUT_MS` | `60000` | `/plan` timeout. `/health` uses a fixed 5 s timeout. |

When `LIVE_API_URL` is unset, the frontend sends **no requests** to any backend.

### `GET /health`

```json
{ "ok": true, "gpu": "…", "tasks": 70, "skills": 127, "weak_threshold": 0.0 }
```

The frontend reaches it through `GET /api/live/health`, which returns `{ configured, reachable, inference, health | error }`. `inference` is `available` only when `gpu` is true; a reachable server without a GPU is reported as `cached-only`.

### `POST /plan`

The frontend sends:

```json
{ "initiative": "<3–500 characters>", "use_llm": false }
```

- The upstream API **defaults `use_llm` to `true`**. The frontend always sends `false` explicitly, so no paid LLM decomposition is ever triggered.
- Text outside 3–500 characters is rejected locally (`invalid_input`) and upstream (HTTP 400).

The response, validated by `LivePlanResponse` in `src/schemas/plan.ts`:

```json
{
  "id": null, "initiative": "…", "source": "live", "status": "…",
  "weak_match": false, "top_task_score": 0.61,
  "phrases": ["…"],
  "tasks":  [{ "id": "OT012", "name": "…", "score": 0.61, "evidence": [ … ] }],
  "skills": [{ "id": "GS…", "name": "…", "score": 0.48, "direct": 0.31, "via_tasks": 0.52,
               "linked_task": "<task NAME>", "group": "…", "domain": "…", "evidence": [ … ] }],
  "seniority": { "Junior": 0.2, "Mid": 0.5, "Senior": 0.3 }
}
```

Notes:

- **`linked_task` is the task's name, not its id** (`initiative_engine.py`, in the skill assembly). The frontend resolves it to an id through the task list in the same response (`linkedTaskId`).
- `seniority` is a `{class: probability}` dictionary.
- Ranks are assigned in response order.

The frontend reaches it through `POST /api/live/plan`. Upstream failures return HTTP 502 and invalid input returns HTTP 400, both as `{ ok: false, error: { code, message } }`. The codes are:

| Code | Meaning |
|---|---|
| `not_configured` | `LIVE_API_URL` unset |
| `timeout` | Exceeded `LIVE_API_TIMEOUT_MS` |
| `network` | Connection refused, DNS failure, or tunnel down |
| `http` | Non-2xx response. A 500 adds a "the backend needs a CUDA GPU" hint. |
| `invalid_response` | The response failed Zod validation |
| `invalid_input` | Text outside 3–500 characters |

## 2. Supabase (read-only)

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Project URL |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Publishable key. `NEXT_PUBLIC_SUPABASE_ANON_KEY` is accepted as a legacy name. |

- **Never configure the service-role or secret key.** `demo:check` fails if `service_role` or `sb_secret_` appears in the client bundle.
- The client is created server-side with `persistSession: false`. Only these SELECTs exist:
  - `GET /api/supabase/status` runs `SELECT count` (head only) on `initiatives` and reads `meta(key, value)`.
  - `GET /api/supabase/initiative?text=` runs `SELECT * FROM initiatives WHERE initiative = :text LIMIT 1`.
- No insert, update, upsert, delete or RPC call exists anywhere in the frontend.

The expected row shape (from `src/export_supabase.py`, read only, never run) is validated by `SupabaseInitiativeRow`:

```
initiative text, tasks jsonb [{rank, task_id, name, score, evidence…}], skills jsonb [{rank, skill_id, name, score, …}], …
```

Rows are normalised by `fromSupabase()`. Group and domain are not stored in the row, so they are shown as unavailable.

**Status:** the remote project's contents were not verified. No Supabase credentials were provided, and none were used.

## 3. Status endpoint

`GET /api/status` returns only booleans: `{ supabase: { configured }, live: { configured, autocheck } }`. No URL or key is ever returned.

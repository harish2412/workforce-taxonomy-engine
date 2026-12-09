# Workforce Taxonomy Engine — Frontend

A Next.js interface for the Workforce Taxonomy Engine capstone. It reads committed analytical artifacts and presents them: the skill and task taxonomies, task–skill relationships, posting-level evidence, workforce and seniority analysis, model evaluation and methodology. It also has a presentation mode for the demo.

It does **not** run the research pipeline, re-embed text, call LLMs or recompute initiative plans. Every number it shows comes from an existing artifact, or from the existing FastAPI service when that service is explicitly configured.

## Quick start

```bash
cd frontend
npm install
npm run build && npm start      # http://localhost:3000  (production build, recommended for demos)
# or
npm run dev                     # development server with hot reload
```

You need no environment variables. With none set, the app runs entirely on the local snapshot in `public/data/` and needs no network access.

## Pages

| Route | Purpose |
|---|---|
| `/` | Home: product summary, verified corpus stats, interactive pipeline and a taxonomy network preview |
| `/planner` | Initiative Planner: shows recorded evaluation outputs for the 60 known initiatives, and live plans only when the FastAPI service is configured. Supporting evidence opens in a drawer |
| `/taxonomy` | Taxonomy Explorer: Skills and Tasks hierarchies as a sunburst or a table, with search and a topic drawer (`?side=skills\|tasks`, `domain`, `group`, `topic`, `view=table`) |
| `/taxonomy/skills/[id]`, `/taxonomy/tasks/[id]` | Detail page for each topic |
| `/insights` | Insights, with three tabs: Semantic Map (2D and 3D UMAP), Relationships (graph, flows, heatmap and pair table) and Workforce (job-family profiles; seniority analysis under an expander) |
| `/evaluation` | Extraction, clustering, ESCO and O*NET alignment, planning scope, grounding, then methodology and known limitations, with details under expanders |
| `/postings`, `/postings/[jobId]` | Job Posting Analyzer: extracted skills and duties highlighted in the source text. It is a secondary page, reachable from search and the mobile menu |
| `/present` | Guided demo (Presentation Mode) with 10 scenes and 5- and 10-minute sequences (`?seq=5` or `?seq=10`) |

Old routes redirect to their new homes (`/overview`, `/explorer`, `/relationships`, `/workforce`, `/seniority`, `/methodology`, `/taxonomy/skills`, `/taxonomy/tasks`); see `next.config.ts`.

Keyboard shortcuts: `⌘K` or `/` opens search. The floating navigation has controls for search, data sources, theme and fullscreen. In Presentation Mode, use the arrow keys or Space to move between scenes, `N` for notes, `F` for fullscreen and `Esc` to exit.

## Scripts

| Script | What it does |
|---|---|
| `npm run dev` / `build` / `start` | Next.js development server, production build and production server (port 3000) |
| `npm run lint` / `typecheck` | ESLint / `tsc --noEmit` |
| `npm test` | Vitest unit, integration and component tests |
| `npm run test:e2e` | Playwright end-to-end and accessibility tests. Starts its own server on port 3210 and uses the installed Chrome. |
| `npm run demo:check` | Pre-demo readiness check (snapshot, integrity, bundle secret scan, routes). Needs `npm start` running. |
| `npm run data:validate` | Validates `public/data/` against the Zod schemas |
| `npm run data:prepare` | Regenerates the snapshot from repository artifacts (reads only; writes only inside `frontend/public/data/`) |
| `npm run data:project` | Recomputes the UMAP projection on CPU in a venv inside `frontend/` |
| `npm run integrity:check` | Verifies that no file outside `frontend/` changed since the recorded baseline |

`review/` holds screenshots of every page, taken with `npx tsx scripts/screenshots.ts` against a running server.

## Optional integrations

Copy `.env.example` to `.env.local` and set only what you need:

- **Supabase, read-only:** `NEXT_PUBLIC_SUPABASE_URL` plus `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (or the anon key). Never use the service-role key. The frontend only ever SELECTs.
- **Live FastAPI (`src/api.py`):** `LIVE_API_URL`, which is server-side only. The backend needs a CUDA GPU. See [docs/BACKEND_INTEGRATION.md](docs/BACKEND_INTEGRATION.md).

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): structure, data flow, rendering and design system
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md): what every snapshot file contains and where it comes from
- [docs/BACKEND_INTEGRATION.md](docs/BACKEND_INTEGRATION.md): the verified FastAPI and Supabase contracts
- [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md): how to run the capstone demo
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md): what the interface cannot do, and why
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md): the test results that were actually executed

## Scope guarantee

All work lives in `frontend/`. Nothing outside it is modified. `npm run integrity:check` compares SHA-256 checksums of every file outside `frontend/` against the baseline recorded before work began.

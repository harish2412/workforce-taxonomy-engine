# Architecture

## Stack

| Area | Packages |
|---|---|
| Framework | Next.js 16 (App Router, Turbopack), React 19, TypeScript in strict mode |
| Styling | Tailwind CSS 4 with CSS-variable design tokens, Radix primitives, cva variants, motion for transitions, next-themes (dark by default) |
| Data | Zod 4 schemas for every file and response; TanStack Query for client fetches; TanStack Table and Virtual for large tables |
| Visualisation | ECharts 6 (modular `echarts/core`, plus echarts-gl for 3D only), @xyflow/react with elkjs for layered graphs |
| Search | cmdk command palette over a statically generated lexical index (`/api/search-index`) |

## Layout

```
src/
  app/
    (app)/            all shell pages: overview, planner, taxonomy, relationships, explorer,
                      postings, workforce, seniority, evaluation, methodology
    present/          Presentation Mode (full-screen, outside the shell)
    api/              route handlers: status, search-index, live/{health,plan}, supabase/{status,initiative}
  components/
    shell/            sidebar, topbar, status menu, command palette, app shell
    ui/               primitives (button, badge, card, tabs, dialog, input, tooltip, meter…)
    common/           page scaffolding, states (empty/error/unavailable/integration-pending), data table, highlighted text
    charts/           ECharts wrapper with theme-aware options
    graph/            ELK-laid-out layered graph
    <feature>/        one folder per page's interactive components
  lib/                formatting, colours, search, CSV export, taxonomy and relationship models,
                      server-side snapshot readers (lib/data)
  schemas/            Zod schemas: snapshot.ts (local files), plan.ts (live and Supabase plan shapes)
  services/           server-only integration clients: config, live-api, supabase
public/data/          the versioned local snapshot (see DATA_SOURCES.md)
scripts/              snapshot preparation, projection, validation, demo check, screenshots, integrity check
tests/, e2e/          Vitest and Playwright suites
```

## Data flow

1. **Snapshot preparation (offline, already done).** `scripts/prepare_snapshot.py` reads the repository's committed CSV, NPY and JSON artifacts read-only and writes compact JSON into `public/data/`. `scripts/project_embeddings.py` computes a CPU UMAP of the existing embeddings. No 4,096-dimensional vectors reach the browser; only 2D and 3D coordinates do.
2. **Server rendering.** Pages are React Server Components. `src/lib/data/*` reads and Zod-validates snapshot files at build time, using `import "server-only"`. Each page passes only the slice it needs to client components. The build prerenders 616 static pages, including one per taxonomy topic and one per posting (`generateStaticParams` with `dynamicParams = false`).
3. **Client islands.** Interactive views (tables, charts, graphs, the planner, the explorer) are client components. Large files that only some interactions need, such as the posting index in the pair inspector, are fetched lazily from `/data/*.json`.
4. **Integrations.** These run only on the server, in route handlers under `src/app/api/`. The browser never sees `LIVE_API_URL`; it gets booleans from `/api/status`. Supabase uses only a publishable key and only SELECT queries.

## Provider resolution in the Initiative Planner

```
initiative text
  ├─ exact match to a recorded initiative (gold, test or demo set)  → recorded evaluation output (labelled partial)
  ├─ Supabase configured   → SELECT initiatives WHERE initiative = text → full plan if a row exists
  ├─ Live API configured   → POST /plan {initiative, use_llm:false}     → full plan
  └─ otherwise             → integration pending. Nothing is estimated. Lexically similar recorded
                               examples are offered, labelled "not a semantic or engine result".
```

Both full-plan sources are normalised into one `CanonicalPlan` (`src/schemas/plan.ts`) and rendered by the same `PlanResult` component.

## Live API client

`src/services/live-api/server.ts`:

- Combines a timeout and the caller's abort with `AbortSignal.any`.
- Validates every response with Zod.
- Maps failures to typed codes: `not_configured`, `timeout`, `network`, `http`, `invalid_response`, `invalid_input`. An HTTP 500 adds a hint that the backend needs a CUDA GPU.
- Makes no request unless `LIVE_API_URL` is set. The topbar health probe runs on click, or on page load only if `LIVE_API_AUTOCHECK=true`.

## Design system

- **Tokens.** `src/app/globals.css` defines the surfaces, text inks (`fg`, `fg-2`, `muted`, `faint`), the accent, the entity hues (`skill`, `task`, `initiative`, `semantic`) and the status hues (`verified`, `partial`, `out`, `unavailable`). Light and dark are each tuned separately, and text inks meet WCAG AA contrast on every surface they are used on (checked by axe in `e2e/a11y.spec.ts`).
- **Domain palette.** `--d1`…`--d8` is an 8-slot categorical palette assigned by domain id in a fixed order, never cycled, with separate light and dark steps. The `--d-req` grey marks "job requirement" domains. It was validated for colour-vision-deficiency separation.
- **Charts.** Charts take their colours from the same tokens through `useChartTheme()`, so they follow the theme. They have thin marks, recessive axes and a tooltip on every mark, and each has an `aria-label`. Tables provide the data in accessible form.
- **States.** Unavailable metrics render as hatched "unavailable" meters, never as zero. Integration-pending, empty and error states are shared components.

## Security headers

`next.config.ts` sets `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin` and `X-Frame-Options: DENY`. `demo:check` scans every built client chunk for credential patterns: `service_role`, Anthropic `sk-ant-` keys, Google `AIza…` keys, and the `LIVE_API_URL` value when one is set.

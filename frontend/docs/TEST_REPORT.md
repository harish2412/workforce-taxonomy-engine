# Test report

Every result below comes from a command that was actually executed on 2026-12-09, against the final code on macOS with Node 24.21.0, Next.js 16.5.1 and Chrome. Nothing is extrapolated.

## Summary

| Check | Command | Result |
|---|---|---|
| Type check | `npm run typecheck` | **Pass** (0 errors, strict mode) |
| Lint | `npm run lint` | **Pass** (0 errors, 0 warnings) |
| Production build | `npm run build` | **Pass**: compiled, 616/616 static pages generated |
| Unit, integration and component tests | `npm test` | **47 / 47 passed** in 13 files |
| End-to-end and accessibility tests | `npm run test:e2e` | **51 / 51 passed** in 5 files (about 18 s) |
| Demo readiness | `npm run demo:check` against `npm start` | **READY: 0 failures, 1 warning** (full initiative plans absent, as expected) |
| Scope integrity | `npm run integrity:check` | See the final report: every file outside `frontend/` was compared with the pre-work baseline |

## Vitest (47 tests)

| File | Tests | Covers |
|---|---|---|
| `unit/format.test.ts` | 8 | Number, percent and score formatting; a genuine zero stays 0 and a missing value renders as "—" |
| `unit/highlight.test.ts` | 4 | Span layering, overlap priority, find highlighting |
| `unit/search.test.ts` | 3 | Lexical index ranking |
| `unit/export.test.ts` | 1 | CSV escaping |
| `unit/relationships.test.ts` | 4 | Relationship-matrix model, on a synthetic matrix |
| `unit/plan-normalize.test.ts` | 3 | Live and Supabase plan normalisation, resolving `linked_task` from name to id |
| `unit/live-api.test.ts` | 5 | With fetch mocked: not configured → no request; body always sends `use_llm:false`; HTTP 500 → GPU hint; invalid shape → `invalid_response`; timeout |
| `unit/config.test.ts` | 2 | Publishable key preferred; public status exposes only booleans |
| `integration/snapshot.test.ts` | 7 | **On the real snapshot:** schema validity, counts, hierarchy, shared-posting counts match the posting index, initiative genuineness and scope rule, every span matches its quote, e-mails masked, projections low-dimensional |
| `component/highlighted-text.test.tsx` | 3 | Rendering and `data-ann` attributes |
| `component/primitives.test.tsx` | 4 | Meter hatches missing values instead of showing 0; ScopeBadge uses a glyph and label, not colour alone; ScoreGauge shows an em dash when no score exists; Stat |
| `component/data-table.test.tsx` | 2 | Sorting, keyboard row activation |
| `component/plan-result.test.tsx` | 1 | Full-plan rendering from a **synthetic fixture** |

## Playwright (51 tests)

The tests run against a production `next start` on port 3210 with **all integration variables empty**, so no external requests are made.

| File | Tests | Covers |
|---|---|---|
| `pages.spec.ts` | 15 | Every route renders without console or page errors; `/` redirects; unknown routes return 404 |
| `flows.spec.ts` | 10 | Command palette search and navigation, theme toggle, status menu, planner (recorded G01, pending new text, D01), posting highlights and deep links, relationships, taxonomy, presentation scene counts (9 / 7 / 10) |
| `live-plan.spec.ts` | 2 | Full-plan rendering with `/api/status` and `/api/live/plan` **stubbed with synthetic fixtures**, plus the error path |
| `a11y.spec.ts` | 22 | axe-core WCAG 2.0/2.1 A and AA rules on 11 key pages in dark and light themes; fails on any serious or critical violation |
| `responsive.spec.ts` | 2 | Pixel 7 emulation: mobile navigation drawer, no horizontal overflow |

### Accessibility audit findings, now fixed

The first axe run failed 20 of 22 page–theme combinations. The fixes were:

- **`--faint` text was below 4.5:1 contrast.** It was darkened in light mode (`#8790a3` → `#60687c`) and lightened in dark mode (`#5d6579` → `#7c849a`).
- **Status inks on tinted badges in light mode were just under 4.5:1.** `--verified`, `--partial` and `--task` were darkened slightly.
- **Confusion-matrix percentages had low contrast on filled cells.** They now use the `fg-2` ink, and the fill is capped at 45%.
- **`label-content-name-mismatch` on the logo link, the search button and the data-sources button.** The `aria-label`s that hid visible text were replaced with visible text plus `sr-only` text.

After the fixes, all 22 audits pass. The audit excludes `<canvas>`; charts carry `aria-label`s instead.

## Not run, and not claimed

- **Lighthouse or Core Web Vitals:** not run, so no performance score is reported.
- **Live FastAPI `/plan`:** no GPU was available. The client is tested with mocked fetch and stubbed routes only.
- **Supabase:** no credentials were provided. Only the unconfigured path is exercised end to end; normalisation is unit-tested with a synthetic row.
- **Firefox, Safari and real mobile devices:** not tested.
- **Manual screen-reader testing:** not performed.

## Visual review

`review/` contains 49 full-page screenshots, produced by `scripts/screenshots.ts` against the production build: every page in dark and light at 1512 × 945, plus a dark mobile set at 390 × 844. They were inspected for clipping, label collisions and theme consistency.

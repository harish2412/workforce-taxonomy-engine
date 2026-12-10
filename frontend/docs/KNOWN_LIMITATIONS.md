# Known limitations

Each limitation below is stated in the UI where it applies, as a notice, an "unavailable" or "integration pending" state, or a caveat. None of them is hidden by estimating a value.

## Capability gaps (listed in `manifest.json` under `missingCapabilities`)

| Gap | Effect in the UI | What would close it |
|---|---|---|
| **No complete initiative plans stored locally** | The planner shows recorded evaluation outputs (ranked task and skill ids, top score, scope status) labelled "not a complete plan". There are no per-item scores or engine evidence. Presentation scene 7 is skipped by default. | Run `src/api.py` on a GPU, or populate Supabase `initiatives` with `src/export_supabase.py` (outside this frontend's remit). |
| **No live inference on CPU** | New initiative text shows "integration pending". Lexically similar recorded examples are offered, labelled "not a semantic or engine result". | A tunnelled `src/api.py` on a CUDA GPU, configured through `LIVE_API_URL` |
| **Limited semantic search** | Only 277 cached query vectors exist, and new text cannot be embedded in the browser or on CPU. The command palette and filters are lexical. | The live API |
| **No live extraction endpoint** | The Job Posting Analyzer shows the 400 processed postings only. Pasting a new description shows "integration pending". | A backend extraction endpoint (none exists) |
| **Remote Supabase unverified** | The provider is shown as "not configured" or "configured · unverified" until the status check succeeds. | Publishable credentials for the project |

## Statistical caveats

- **The corpus is a stratified sample:** 400 postings, 19 families of 21–22 each. Family-level shares describe this sample, not the labour market.
- **Junior→senior comparisons rest on 5–6 postings per side** in each family. They are labelled "Small groups: treat as directional".
- **Seniority on three bands:** skills alone reach 50.1% accuracy (majority baseline 34.9%), while title keywords reach 69.2%. The UI shows both, rather than only the favourable comparison.
- **Initiative evaluation labels** come from a 30-item gold set. Its expected labels were written against an earlier taxonomy, remapped to the current topics, and then checked by one team member, who confirmed all 30. The ablation section shows this as a "Label caveat".
- **UMAP coordinates are for orientation only.** Distances in 2D or 3D are not similarities, and topic membership comes from Leiden clustering, not from the projection.

## Interface limitations

- **Accessibility:** canvas charts (ECharts) are exposed to assistive technology through an `aria-label` summary. The key figures are also given in tables or text (taxonomy table view, pair table, evaluation tables), but not every chart has a table equivalent. Individual chart marks are not keyboard-focusable. The axe audit excludes `<canvas>` elements for this reason.
- **Large graphs:** the relationship graph caps the visible edges with a top-k selector for legibility. The full matrix is in the heatmap and pair table.
- **Snapshot staleness:** the snapshot is a point-in-time copy (`wte-snapshot-20261209-160334`). If repository artifacts change, rerun `npm run data:prepare`. The Methodology page lists the SHA-256 checksum of each source as it was when the snapshot was taken.
- **Performance:** no Lighthouse audit was run, so no performance score is claimed.
- **Browsers:** tested with Chrome (desktop) and Chrome with Pixel 7 emulation (mobile) only.

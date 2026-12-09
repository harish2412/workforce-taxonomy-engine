# Demo guide

## Before the demo (5 minutes)

```bash
cd frontend
npm install                      # first time only
npm run build
npm start                        # http://localhost:3000; leave it running
npm run demo:check               # in a second terminal: expect "READY — 0 failure(s)"
```

`demo:check` validates the snapshot, runs its internal integrity checks, confirms that the presentation build exists, scans the client bundle for secrets, reports which integrations are configured, and requests the key routes. One warning is expected: *full initiative plans absent*.

- **The demo needs no network.** Do not set `LIVE_API_URL` unless a GPU node running `src/api.py` is tunnelled and has been tested with "Check now" in the topbar status menu.
- **Theme.** The default is dark. Use the topbar sun/moon to switch; light mode usually projects better.
- **Browser.** Use Chrome at 100% zoom, fullscreen (`F` in Presentation Mode).

## Presentation Mode

Open `/present`. The sequences are:

| URL | Scenes | Count |
|---|---|---|
| `/present` or `/present?seq=10` | all except scene 7 | 9 |
| `/present?seq=5` | 1 problem · 2 corpus · 3 skills · 5 relationships · 6 evaluation · 8 scope · 10 limits | 7 |
| `/present?planning=1` | includes scene 7, showing a recorded evaluation output, clearly labelled as partial | 10 (`seq=10`) |

**Scene 7 is skipped by default** because no complete engine plans exist locally. Include it only if you will explain that it shows the engine's recorded task and skill ids for a gold initiative, not a full plan with evidence.

Controls:

| Key | Action |
|---|---|
| → / Space / PageDown | Next scene |
| ← / PageUp | Previous scene |
| Home / End | First / last scene |
| N | Speaker notes |
| F | Fullscreen |
| Esc | Exit to the app |

The timer and progress tabs are in the top bar.

## Suggested live walk-through (after the slides)

1. **Overview.** Corpus scale (400 postings, 19 families), the pipeline, and evidence grounding at 100%.
2. **Job Posting Analyzer.** Open any posting, for example `/postings/3884429684`. Toggle the Skills, Duties and Rule+NLP layers and click a highlighted span to show the verbatim quote.
3. **Skill Taxonomy.** Show the treemap, then drill into a topic. Every statement links back to its posting.
4. **Task–Skill Relationships.** Graph view: focus a task, change the metric (semantic, co-occurrence, combined), then open a pair to see the postings that share it.
5. **Initiative Planner.** Choose a gold example, for example G01 (*"Reduce handoff errors between the ED and inpatient teams…"*). Point out the **"Recorded evaluation output — not a complete plan"** notice, the scope badge and the "map" edges. Then type new text, for example D01, to show the honest **integration-pending** state: nothing is estimated.
6. **Model Evaluation.** Extraction F1 with confidence intervals, the Leiden sweep, initiative ablation (active configuration highlighted) and scope detection.
7. **Seniority & Mobility.** The classifier against baselines, then junior→senior gaps. Say that each comparison rests on 5–6 postings per side, so the results are directional.
8. **Methodology.** Active config, provider status and source checksums.

## Questions to prepare for

- **"Can it plan a new initiative live?"** Only with `src/api.py` running on a CUDA GPU. The UI shows "integration pending" rather than guessing. See BACKEND_INTEGRATION.md.
- **"Where do the planner's links come from?"** For recorded outputs, from the task–skill relationship matrix (mapping affinity, labelled "map"). They are not per-plan engine links.
- **"Is the 2D map the clustering?"** No. It is a UMAP of the same embeddings, for orientation only. Topic membership comes from Leiden.

## If something goes wrong

| Symptom | Fix |
|---|---|
| Port 3000 busy | `npx next start -p 3001` |
| Blank charts | Hard refresh. Charts load lazily, so wait a moment after navigation. |
| The status menu shows the Live API as "Unreachable" | Unset `LIVE_API_URL` and restart. The demo does not need it. |
| You need to fall back to static images | `review/*.png` has every page in dark, light and mobile. |

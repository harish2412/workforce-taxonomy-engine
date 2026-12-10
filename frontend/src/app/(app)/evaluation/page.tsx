import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AlertTriangle, Check, Database, HardDrive, Server, X } from "lucide-react";
import { Disclosure, InfoTip, Page, PageHeader, Provenance, Stat } from "@/components/common/page";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Notice } from "@/components/common/states";
import { SimpleTable } from "@/components/common/simple-table";
import { F1Plot } from "@/components/evaluation/f1-plot";
import { ScopeStrip, SweepCharts } from "@/components/evaluation/charts";
import { ProviderBadge } from "@/components/shell/provider-badge";
import { loadOptionalSnapshot, loadSnapshot } from "@/lib/data/server";
import { SNAPSHOT_FILES } from "@/lib/data/registry";
import { fmt } from "@/lib/utils";

export const metadata: Metadata = { title: "Evaluation" };

const SECTIONS = [
  ["extraction", "Extraction"],
  ["clustering", "Clustering"],
  ["validation", "ESCO & O*NET"],
  ["planning", "Planning"],
  ["grounding", "Grounding"],
  ["methodology", "Methodology"],
] as const;

const STAGES = [
  { t: "Corpus", d: "400 public job postings sampled across 19 job families (21–22 each). Contact details are masked in this interface.", a: ["data/raw/sample_postings.csv"] },
  { t: "Skill extraction", d: "Gemini 3.5 Flash-Lite (prompt v3) extracts every skill mention with a verbatim quote, category and required/preferred level. Selected over three other prompts and the Rule + NLP baseline on semantic F1.", a: ["data/processed/gemini_statement_postings.csv", "data/processed/gemini_unique_statements.csv"] },
  { t: "Duty extraction", d: "Claude extracts duty statements with quotes; a second model labels each as duty / skill / requirement / unsupported. Only verified duties (5,480) are clustered.", a: ["data/own_tasks/task_statements.csv", "outputs/eval/task_extraction_quality.txt"] },
  { t: "Embedding", d: "Qwen3-Embedding-8B (4,096-d) embeds every unique statement. Vectors stay on the server; this interface ships only a 2D/3D projection.", a: ["data/processed/gemini_embeddings.npy", "data/processed/own_task_embeddings.npy"] },
  { t: "Topic discovery", d: "Leiden community detection on a k-NN cosine graph; resolution chosen by a stability rule over resampled reruns. 130 skill topics (one noise topic removed) and 70 task topics.", a: ["data/processed/skill_leiden_labels.npy", "outputs/eval/leiden_choice_skill_gemini.json"] },
  { t: "Naming and hierarchy", d: "Topics are named, rated (coherent / mixed / low specificity) and placed into groups and domains; groups were reviewed and renamed where incoherent.", a: ["outputs/skill_leiden/skill_hierarchy.csv", "outputs/own_tasks/task_hierarchy.csv"] },
  { t: "Task → skill mapping", d: "Each task–skill pair gets a semantic score (centroid cosine) and a co-occurrence score (Jaccard over postings); affinity = 0.5·semantic + 0.5·co-occurrence rescaled to the semantic range.", a: ["outputs/own_tasks/task_skill_mapping.csv", "outputs/cooccurrence/own_task_skill_cooccurrence.npz"] },
  { t: "Initiative engine", d: "An initiative is embedded and matched to task topics (top 5) and skill topics (top 8) — skills scored by α·direct match + (1 − α)·support via the selected tasks — then deduplicated, with grounded evidence and a scope status.", a: ["src/initiative_engine.py", "config.yaml"] },
];

function Section({ id, title, lead, children }: { id: string; title: string; lead: ReactNode; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="scroll-mt-28">
      <h2 id={`${id}-h`} className="text-[26px] font-semibold tracking-[-0.025em] text-fg">{title}</h2>
      <p className="mt-2 mb-6 max-w-[68ch] text-[15px] leading-relaxed text-muted">{lead}</p>
      <div className="space-y-4">{children}</div>
    </section>
  );
}

/** Paired comparison bars: one metric, two methods, on a shared 0–max scale. */
function Pair({ label, a, b, max, info }: { label: string; a: { name: string; v: number | null | undefined }; b: { name: string; v: number | null | undefined }; max: number; info?: ReactNode }) {
  return (
    <div>
      <div className="mb-3 flex items-center gap-1.5 text-[13px] font-medium text-fg">{label}{info ? <InfoTip>{info}</InfoTip> : null}</div>
      {[a, b].map((x, k) => (
        <div key={x.name} className="mb-2 grid grid-cols-[84px_1fr_48px] items-center gap-3 text-[13px]">
          <span className={k === 0 ? "font-medium text-fg" : "text-muted"}>{x.name}</span>
          <span className="h-2.5 overflow-hidden rounded-full bg-surface-3">
            <span className="block h-full rounded-full" style={{ width: `${((x.v ?? 0) / max) * 100}%`, background: k === 0 ? "linear-gradient(90deg,var(--accent),var(--accent-2))" : "var(--unavailable)" }} />
          </span>
          <span className="num text-right text-fg-2">{fmt.score(x.v)}</span>
        </div>
      ))}
    </div>
  );
}

export default async function EvaluationPage() {
  const [ev, m, projS] = await Promise.all([loadSnapshot("evaluation"), loadSnapshot("manifest"), loadOptionalSnapshot("projectionSkills")]);
  const x = ev.extraction;
  const sel = x.decisionSemantic.match(/SELECTED:\s*(.+)/)?.[1]?.trim() ?? "";
  const ac = ev.initiatives.activeConfig;
  const isActive = (r: (typeof ev.initiatives.goldSummary)[number]) => r.alpha === ac.alpha && r.cooc_weight === ac.coocWeight && r.dedupe === ac.dedupe && r.llm_decomposition === ac.llmDecomposition;
  const active = ev.initiatives.goldSummary.find(isActive);
  const testRows = ev.scope.results.filter((r) => r.source.includes("test") || r.query_id.startsWith("T"));
  const sweep = ev.clustering.sweeps.skill_gemini;
  const g = ev.grounding;
  const verdicts = (rows: { verdict: string }[]) => rows.reduce<Record<string, number>>((a, r) => ((a[r.verdict] = (a[r.verdict] ?? 0) + 1), a), {});
  const sv = verdicts(ev.hierarchyReview.skill);
  const tv = verdicts(ev.hierarchyReview.task);
  const famMethods = [...new Set(x.semanticByFamily.map((r) => r.method))];
  const fams = [...new Set(x.semanticByFamily.map((r) => r.job_family))].sort();
  const best = x.semantic.find((r) => r.method === sel);
  const rule = x.semantic.find((r) => r.method.startsWith("Rule"));
  const bl = x.lexical.find((r) => r.method === sel);
  const rl = x.lexical.find((r) => r.method.startsWith("Rule"));
  const cl = (side: string, method: string) => ev.clustering.comparison.find((r) => r.side === side && r.method === method);
  const lS = cl("skill_gemini", "Leiden");
  const kS = cl("skill_gemini", "k-means");
  const lT = cl("task", "Leiden");
  const kT = cl("task", "k-means");
  const onet = ev.reference.onetSummary.find((r) => r.method === "Leiden") as Record<string, number> | undefined;
  const sc = m.activeConfig.scoring as Record<string, unknown>;

  return (
    <Page>
      <PageHeader
        title="Evaluation"
        description="How well the engine works, measured against human annotations and external taxonomies. Every number is read from the team's committed evaluation outputs; intervals are 95% bootstrap intervals where the source provides them."
      />

      <div className="mb-10 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Skill extraction F1" value={fmt.score(best?.f1)} sub={`vs ${fmt.score(rule?.f1)} for the rule-based baseline`} accent="var(--skill)" info="Semantic match: a predicted skill counts as correct when its Qwen3 cosine to a gold skill is ≥ 0.6." />
        <Stat label="Topic stability (ARI)" value={fmt.score(lS?.stability_ari)} sub={`Leiden, vs ${fmt.score(kS?.stability_ari)} for k-means`} accent="var(--accent)" info="Adjusted Rand index between topic assignments across resampled reruns. Higher means topics survive resampling." />
        <Stat label="ESCO coverage" value={fmt.pct0(ev.reference.escoWeightedCoverage.gemini)} sub="skill statements with an ESCO neighbour ≥ 0.7" accent="var(--task)" />
        <Stat label="Evidence grounded" value={fmt.pct0(((g.taskExact ?? 0) + (g.skillVerbatim ?? 0)) / ((g.taskStatements ?? 0) + (g.skillStatements ?? 0) || NaN))} sub={`${fmt.int((g.taskExact ?? 0) + (g.skillVerbatim ?? 0))} quotes found verbatim`} accent="var(--verified)" />
      </div>

      <nav aria-label="Sections" className="glass-strong sticky top-[5.25rem] z-20 mb-14 flex gap-0.5 overflow-x-auto rounded-full p-1">
        {SECTIONS.map(([id, label]) => (
          <a key={id} href={`#${id}`} className="rounded-full px-4 py-1.5 text-[13px] whitespace-nowrap text-muted transition-colors hover:bg-surface-3 hover:text-fg">{label}</a>
        ))}
      </nav>

      <div className="space-y-20">
        <Section id="extraction" title="Extraction" lead="Four LLM prompts and a rule-based NLP baseline, scored against human-annotated postings. The selected Gemini prompt finds skills most accurately; duties were checked by a second model.">
          <Card>
            <CardHeader title="Skill extraction F1, semantic match" description="Point = F1 · bar = 95% interval · cosine ≥ 0.6 to a gold skill" />
            <CardBody><F1Plot rows={x.semantic} selected={sel} /></CardBody>
          </Card>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
            <Stat label="Selected extractor, lexical F1" value={fmt.score(bl?.f1)} sub={`vs ${fmt.score(rl?.f1)} for Rule + NLP`} />
            <Stat label="Duty precision" value={fmt.score(x.taskExtraction.precision)} sub={`recall ${fmt.score(x.taskExtraction.recall)} · ${fmt.int(x.taskExtraction.duties)} duties kept`} accent="var(--task)" info="Automated verifier judgements, sanity-checked by a 10-posting human spot check." />
            <Stat label="Selected extractor" value={<span className="text-[18px]">{sel}</span>} sub={`95% CI ${best?.f1_ci ?? "—"}`} />
          </div>
          <Disclosure title="Detailed extraction results" hint="Lexical match, the decision record and F1 by job family">
            <Card>
              <CardHeader title="Lexical match" description="Stricter string overlap — all methods score lower" />
              <CardBody><F1Plot rows={x.lexical} selected={sel} /></CardBody>
            </Card>
            <Card>
              <CardHeader title="Decision record" description="As written by the selection script" />
              <CardBody><pre className="overflow-x-auto font-mono text-xs leading-relaxed whitespace-pre-wrap text-fg-2">{x.decisionSemantic}</pre></CardBody>
            </Card>
            <Card className="overflow-hidden">
              <CardHeader title="F1 by job family (semantic)" description="Values below 0.85 are highlighted" />
              <SimpleTable
                caption="F1 by job family"
                dense
                rows={fams}
                cols={[
                  { key: "f", header: "Job family", cell: (f) => <span className="text-fg-2">{f}</span> },
                  ...famMethods.map((mm) => ({
                    key: mm,
                    header: <span title={mm}>{mm.replace("Gemini ", "").replace(", ", " · ").slice(0, 22)}</span>,
                    align: "right" as const,
                    cell: (f: string) => {
                      const r = x.semanticByFamily.find((y) => y.method === mm && y.job_family === f);
                      return <span className="num" style={{ color: r && r.f1 < 0.85 ? "var(--partial)" : undefined }}>{fmt.score(r?.f1, 2)}</span>;
                    },
                  })),
                ]}
              />
            </Card>
            <Provenance sources={["outputs/eval/extractor_comparison_semantic.csv", "outputs/eval/extractor_comparison.csv", "outputs/eval/extractor_comparison_by_family_semantic.csv", "outputs/eval/extractor_decision_semantic.txt", "outputs/eval/task_extraction_quality.txt"]} />
          </Disclosure>
        </Section>

        <Section id="clustering" title="Clustering" lead="Leiden and k-means at the same number of topics. Leiden topics are markedly more stable when the data are resampled, at a similar silhouette — topics that survive resampling are the ones a planner can rely on.">
          <Card>
            <CardBody className="grid gap-8 pt-5 md:grid-cols-2">
              <Pair label="Skills: stability ARI" a={{ name: "Leiden", v: lS?.stability_ari }} b={{ name: "k-means", v: kS?.stability_ari }} max={1} info="Adjusted Rand index across resampled reruns." />
              <Pair label="Tasks: stability ARI" a={{ name: "Leiden", v: lT?.stability_ari }} b={{ name: "k-means", v: kT?.stability_ari }} max={1} />
              <Pair label="Skills: silhouette" a={{ name: "Leiden", v: lS?.silhouette }} b={{ name: "k-means", v: kS?.silhouette }} max={0.2} info="Cluster separation in embedding space; scale shown 0–0.2." />
              <Pair label="Tasks: silhouette" a={{ name: "Leiden", v: lT?.silhouette }} b={{ name: "k-means", v: kT?.silhouette }} max={0.2} />
            </CardBody>
          </Card>
          <Disclosure title="Full clustering comparison" hint="Every method and side, plus the Leiden resolution sweep">
            <Card className="overflow-hidden">
              <SimpleTable
                caption="Clustering comparison"
                rows={ev.clustering.comparison}
                highlight={(r) => r.method === "Leiden" && r.side === "skill_gemini"}
                cols={[
                  { key: "side", header: "Side", cell: (r) => <span className="text-fg">{r.side === "skill_gemini" ? "Skills (Gemini, final)" : r.side === "skill" ? "Skills (Rule + NLP ablation)" : "Tasks"}</span> },
                  { key: "m", header: "Method", cell: (r) => r.method },
                  { key: "t", header: "Topics", align: "right", cell: (r) => <span className="num">{r.topics}</span> },
                  { key: "ari", header: "Stability ARI", align: "right", cell: (r) => <span className="num text-fg">{fmt.score(r.stability_ari)}</span> },
                  { key: "sd", header: "± sd", align: "right", cell: (r) => <span className="num text-faint">{fmt.score(r.stability_ari_sd)}</span> },
                  { key: "p", header: "Persistence", align: "right", cell: (r) => <span className="num">{fmt.score(r.persistence)}</span> },
                  { key: "sil", header: "Silhouette", align: "right", cell: (r) => <span className="num">{fmt.score(r.silhouette)}</span> },
                  { key: "tiny", header: "Tiny topics", align: "right", cell: (r) => <span className="num">{fmt.int(r.tiny_topics)}</span> },
                  { key: "med", header: "Median size", align: "right", cell: (r) => <span className="num">{fmt.int(r.median_size)}</span> },
                ]}
              />
            </Card>
            {sweep && (
              <Card>
                <CardHeader title="Leiden resolution sweep — skills (final)" description={`Rule: ${sweep.choice.rule} · chosen ${sweep.choice.topics} topics at resolution ${sweep.choice.resolution}, k-NN ${sweep.choice.knn}`} />
                <CardBody><SweepCharts rows={sweep.rows} chosen={sweep.choice.topics} /></CardBody>
              </Card>
            )}
            <div className="grid gap-4 lg:grid-cols-2">
              {[
                { t: "Skill group review", v: sv, renames: ev.hierarchyReview.skillRenames },
                { t: "Task group review", v: tv, renames: ev.hierarchyReview.taskRenames },
              ].map((b) => (
                <Card key={b.t} className="overflow-hidden">
                  <CardHeader title={b.t} description={Object.entries(b.v).map(([k, n]) => `${n} ${k}`).join(" · ")} actions={<InfoTip>Each group was reviewed for coherence; incoherent groups were split or renamed and the hierarchy rebuilt.</InfoTip>} />
                  <SimpleTable
                    caption={`${b.t} renames`}
                    dense
                    rows={b.renames.slice(0, 8) as Record<string, unknown>[]}
                    cols={[
                      { key: "o", header: "Was", cell: (r) => <span className="text-faint line-through decoration-faint/50">{String(r.old ?? "")}</span> },
                      { key: "n", header: "Now", cell: (r) => <span className="text-fg-2">{String(r.new ?? "")}</span> },
                    ]}
                  />
                </Card>
              ))}
            </div>
            <Provenance sources={["outputs/eval/clustering_method_comparison.csv", "outputs/eval/leiden_sweep_skill_gemini.csv", "outputs/eval/leiden_choice_skill_gemini.json", "outputs/skill_leiden/skill_hierarchy_review.csv", "outputs/own_tasks/task_hierarchy_review.csv"]} note="130 Leiden topics selected; one noise topic later removed → 129 (127 skill + 2 requirement)." />
          </Disclosure>
        </Section>

        <Section id="validation" title="ESCO and O*NET validation" lead="External taxonomies are a reference point, not ground truth. Coverage asks whether each statement has a close neighbour in ESCO (skills) or in O*NET detailed work activities (tasks).">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="ESCO coverage, skills" value={fmt.pct(ev.reference.escoWeightedCoverage.gemini)} sub={`${fmt.int(ev.reference.escoStatements)} statements, cos ≥ 0.7`} accent="var(--skill)" />
            <Stat label="ESCO coverage, Rule + NLP" value={fmt.pct(ev.reference.escoWeightedCoverage.ruleNlpAblation)} sub="ablation baseline" />
            <Stat label="O*NET coverage, tasks" value={fmt.pct(onet?.["statement_coverage_0.7"])} sub={`median best similarity ${fmt.score(onet?.median_best_similarity)}`} accent="var(--task)" />
            <Stat label="O*NET GWA purity vs shuffled" value={`${fmt.pct0(onet?.purity_gwa)} vs ${fmt.pct0(onet?.purity_gwa_shuffled)}`} sub="topics group activities far above chance" />
          </div>
          <Provenance sources={["outputs/skill_leiden/esco_eval_leiden.csv", "outputs/skill_leiden_rulenlp/esco_eval_leiden_rulenlp.csv", "outputs/eval/task_onet_summary.csv"]} />
        </Section>

        <Section id="planning" title="Initiative planning" lead={<>30 initiatives with human-labelled tasks and skills, plus a held-out test set for scope detection. hit@k is the share of initiatives with at least one expected item in the engine&apos;s top k.</>}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Task hit@3" value={fmt.pct(active?.["task_hit@3"])} sub={`hit@1 ${fmt.pct(active?.["task_hit@1"])}`} accent="var(--task)" />
            <Stat label="Skill hit@3" value={fmt.pct(active?.["skill_hit@3"])} sub={`hit@5 ${fmt.pct(active?.["skill_hit@5"])}`} accent="var(--skill)" />
            <Stat label="Scope AUC (test)" value={fmt.score(ev.scope.report.test.auc)} sub={`all 60: ${fmt.score(ev.scope.report.all.auc)}`} accent="var(--initiative)" info="Area under the ROC curve for the top task score separating in-scope from out-of-scope initiatives." />
            <Stat label="Scope 3-way accuracy (test)" value={fmt.pct(ev.scope.report.test.threeWayAccuracy)} sub={`out-of-scope caught ${fmt.pct(ev.scope.report.test.outOfScopeCaught)}`} />
          </div>
          <Notice tone="partial" icon={<AlertTriangle />} title="Label caveat">
            Expected labels were written against an earlier taxonomy, remapped to the current topics and then checked by a team member (30 of 30 confirmed). With one reviewer and 30 initiatives, treat hit@k as indicative.
          </Notice>
          <Card>
            <CardHeader title={`Scope detection on test initiatives (n = ${testRows.length})`} description={<>Each dot is one initiative, placed by its top task score. Rule: {ev.scope.rule}, threshold t = {ev.scope.threshold}. Hollow diamonds were misclassified.</>} />
            <CardBody><ScopeStrip rows={testRows} threshold={ev.scope.threshold} /></CardBody>
          </Card>
          <Disclosure title="Configuration ablation and per-initiative results" hint="Every configuration on the gold set, and each test initiative">
            <Card className="overflow-hidden">
              <CardHeader title="Configuration ablation" description="α weights direct initiative→skill match against support via tasks; w is the co-occurrence weight" actions={<Badge tone="accent">active: α {ac.alpha} · w {ac.coocWeight} · LLM {ac.llmDecomposition ? "on" : "off"}</Badge>} />
              <SimpleTable
                caption="Gold set ablation"
                dense
                rows={ev.initiatives.goldSummary}
                highlight={isActive}
                cols={[
                  { key: "llm", header: "LLM", cell: (r) => (r.llm_decomposition ? <Badge tone="partial">on</Badge> : <span className="text-faint">off</span>) },
                  { key: "a", header: "α", align: "right", cell: (r) => <span className="num">{r.alpha}</span> },
                  { key: "w", header: "w", align: "right", cell: (r) => <span className="num">{r.cooc_weight}</span> },
                  { key: "d", header: "Dedupe", align: "center", cell: (r) => (r.dedupe ? <Check className="mx-auto size-3.5 text-muted" /> : <X className="mx-auto size-3.5 text-faint" />) },
                  ...(["task_hit@1", "task_hit@3", "task_R@5", "skill_hit@1", "skill_hit@3", "skill_hit@5", "skill_R@5"] as const).map((k) => ({ key: k, header: k.replace("_", " "), align: "right" as const, cell: (r: (typeof ev.initiatives.goldSummary)[number]) => <span className="num">{fmt.score(r[k], 3)}</span> })),
                ]}
              />
            </Card>
            <Card className="overflow-hidden">
              <CardHeader title="Scope test results" description={`In vs out accuracy ${fmt.pct(ev.scope.report.test.inOutAccuracy)} on the test set; ${fmt.pct(ev.scope.report.all.inOutAccuracy)} on all 60`} />
              <SimpleTable
                caption="Scope test results"
                dense
                rows={testRows}
                cols={[
                  { key: "id", header: "ID", cell: (r) => <span className="num text-muted">{r.query_id}</span> },
                  { key: "i", header: "Initiative", cell: (r) => <span className="line-clamp-1 text-fg-2" title={r.initiative}>{r.initiative}</span> },
                  { key: "e", header: "Expected", cell: (r) => <span className="text-xs">{r.expected_status.replace("_", " ")}</span> },
                  { key: "p", header: "Predicted", cell: (r) => <span className="text-xs">{r.predicted_status.replace("_", " ")}</span> },
                  { key: "s", header: "Score", align: "right", cell: (r) => <span className="num">{fmt.score(r.top_task_score)}</span> },
                  { key: "n", header: "≥ t", align: "right", cell: (r) => <span className="num">{r.tasks_above_threshold}</span> },
                  { key: "c", header: "", align: "center", cell: (r) => (r.correct ? <Check className="mx-auto size-3.5 text-verified" aria-label="correct" /> : <X className="mx-auto size-3.5 text-out" aria-label="wrong" />) },
                  { key: "note", header: "Note", cell: (r) => <span className="text-xs text-faint">{r.note ?? ""}</span> },
                ]}
              />
            </Card>
            <Provenance sources={["outputs/eval/gold_eval_summary.csv", "outputs/eval/gold_eval_per_initiative.csv", "outputs/gold_set_leiden.csv", "outputs/eval/test_queries_results.csv", "outputs/eval/test_queries_report.txt", "data/eval/test_queries.csv"]} />
          </Disclosure>
        </Section>

        <Section id="grounding" title="Evidence grounding" lead="Every statement must quote its posting. The grounding check searches for each quote in the original text.">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Task quotes found exactly" value={`${fmt.int(g.taskExact)} / ${fmt.int(g.taskStatements)}`} sub={fmt.pct((g.taskExact ?? NaN) / (g.taskStatements ?? NaN))} accent="var(--verified)" />
            <Stat label="Skill quotes found verbatim" value={`${fmt.int(g.skillVerbatim)} / ${fmt.int(g.skillStatements)}`} sub={fmt.pct((g.skillVerbatim ?? NaN) / (g.skillStatements ?? NaN))} accent="var(--verified)" />
            <Stat label="Gold evidence quotes" value={fmt.int(g.goldEvidenceQuotes)} sub="shown for the gold initiatives" />
            <Stat label="Grounding failures" value={fmt.int(g.failures)} />
          </div>
          <Provenance sources={["outputs/eval/grounding_report.txt", "outputs/eval/grounding_tasks.csv", "outputs/eval/grounding_failures.csv"]} />
        </Section>

        <Section id="methodology" title="Methodology" lead="The pipeline the team ran offline. This interface reads each stage's committed output and never reruns a stage.">
          <Card>
            <ol className="relative px-5 py-6 sm:px-7">
              <span aria-hidden className="absolute top-10 bottom-10 left-[39px] w-px bg-gradient-to-b from-accent via-accent-2 to-task sm:left-[47px]" />
              {STAGES.map((s, i) => (
                <li key={s.t} className="relative grid grid-cols-[32px_minmax(0,1fr)] gap-4 py-3">
                  <span className="num relative z-10 flex size-8 items-center justify-center rounded-full border border-border bg-raised text-xs font-semibold text-fg-2">{i + 1}</span>
                  <div>
                    <div className="text-[15px] font-medium text-fg">{s.t}</div>
                    <p className="mt-1 max-w-[70ch] text-[13.5px] leading-relaxed text-muted">{s.d}</p>
                  </div>
                </li>
              ))}
            </ol>
          </Card>

          <Card>
            <CardHeader title="Known limitations" description="Stated plainly so they are never mistaken for missing polish" />
            <CardBody>
              <ul className="space-y-2.5 text-[13.5px] leading-relaxed text-fg-2">
                {m.missingCapabilities.map((c) => <li key={c.id} className="flex gap-3"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-unavailable" />{c.detail}</li>)}
                <li className="flex gap-3"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-unavailable" />Gold-set expected labels were remapped automatically to the current taxonomy and not reviewed.</li>
                <li className="flex gap-3"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-unavailable" />Family-level results rest on 21–22 postings per family and junior→senior comparisons on 5–6 postings per side; read them as directional.</li>
                <li className="flex gap-3"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-unavailable" />Search in this interface is lexical (names, descriptions, statement text), not semantic.</li>
                {m.warnings.map((w) => <li key={w} className="flex gap-3"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-partial" />{w}</li>)}
              </ul>
            </CardBody>
          </Card>

          <Disclosure title="Configuration, data sources and privacy" hint="Active scoring settings, where this interface reads from, and how data is protected">
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader title="Active configuration" description={`Read from ${m.activeConfig.file}`} />
                <CardBody>
                  <dl className="grid grid-cols-[170px_1fr] gap-x-4 gap-y-2 text-[13px]">
                    {[
                      ["Embedding model", m.activeConfig.embeddingModel],
                      ["Extraction LLM", m.activeConfig.extractionLlm ? `${m.activeConfig.extractionLlm.provider} · ${m.activeConfig.extractionLlm.model} · ${m.activeConfig.extractionLlm.variant}` : "—"],
                      ["LLM decomposition", m.activeConfig.llmDecomposition ? "on" : "off"],
                      ["Top tasks / top skills", `${sc.top_tasks} / ${sc.top_skills}`],
                      ["α (direct vs via-task)", String(sc.alpha)],
                      ["Co-occurrence weight", String(sc.cooc_weight)],
                      ["Dedupe threshold", String(sc.dedupe_threshold)],
                      ["Gold set", m.activeConfig.goldSet],
                    ].map(([k, v]) => (
                      <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="num break-all text-fg-2">{v}</dd></div>
                    ))}
                  </dl>
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Data providers" description="Where this interface reads from" />
                <CardBody className="space-y-3.5 text-[13px]">
                  {[
                    { i: <HardDrive />, t: "Local snapshot (active)", d: "Validated JSON in frontend/public/data, generated read-only from the artifacts above. Every file has a Zod schema and integrity checks.", b: <Badge tone="verified">active</Badge> },
                    { i: <Database />, t: "Supabase (optional, read-only)", d: "SELECT-only client with a publishable key; no insert, update or delete path exists in the code.", b: <ProviderBadge provider="supabase" /> },
                    { i: <Server />, t: "Live API (optional)", d: "Server-side adapter over the existing FastAPI service (src/api.py), with timeouts, cancellation and response validation. New initiatives need a CUDA GPU upstream.", b: <ProviderBadge provider="live" /> },
                  ].map((p) => (
                    <div key={p.t} className="flex gap-3">
                      <span className="mt-0.5 text-muted [&_svg]:size-4">{p.i}</span>
                      <div className="flex-1"><div className="flex items-center justify-between gap-2"><span className="font-medium text-fg">{p.t}</span>{p.b}</div><p className="mt-0.5 leading-relaxed text-muted">{p.d}</p></div>
                    </div>
                  ))}
                </CardBody>
              </Card>
            </div>
            <Card>
              <CardHeader title="Privacy and safety" />
              <CardBody className="grid gap-3 text-[13px] leading-relaxed text-fg-2 md:grid-cols-2">
                <p><span className="font-medium text-fg">Personal data.</span> {m.privacy.piiMasking} ({fmt.int(m.privacy.maskedSpans)} spans). Character offsets are preserved, so every highlighted span still points at the right text.</p>
                <p><span className="font-medium text-fg">Credentials.</span> Only publishable Supabase keys are read; the live API URL stays on the server. No Gemini, Anthropic or service-role credential exists in the frontend.</p>
                <p><span className="font-medium text-fg">Vectors.</span> The 4,096-dimensional embeddings are never sent to the browser — only normalised 2D/3D coordinates{projS ? `, computed with UMAP ${projS.umapVersion} on CPU in ${projS.seconds.toFixed(0)} s` : ""}.</p>
                <p><span className="font-medium text-fg">Model calls.</span> The interface makes no LLM calls. Live planning, if enabled, always sends <code>use_llm: false</code>.</p>
              </CardBody>
            </Card>
          </Disclosure>

          <Disclosure title="LLM usage and historical artifacts" hint="Token usage recorded by the pipeline">
            <Card className="overflow-hidden">
              <SimpleTable
                caption="LLM usage"
                dense
                rows={ev.llmUsage as Record<string, unknown>[]}
                cols={[
                  { key: "s", header: "Stage", cell: (r) => <span className="text-fg-2">{String(r.stage)}</span> },
                  { key: "m", header: "Model", cell: (r) => <span className="num text-xs">{String(r.model)}</span> },
                  { key: "c", header: "Calls", align: "right", cell: (r) => <span className="num">{fmt.int(r.calls)}</span> },
                  { key: "t", header: "Tokens", align: "right", cell: (r) => <span className="num">{fmt.int(r.total_tokens)}</span> },
                ]}
              />
            </Card>
            <Notice tone="neutral" title="Historical artifacts deliberately not shown">
              <ul className="mt-1 list-disc space-y-0.5 pl-4">{ev.historicalNotIncluded.map((h) => <li key={h}>{h}</li>)}</ul>
            </Notice>
            <Provenance sources={["outputs/eval/token_usage_summary.csv"]} />
          </Disclosure>

          <Disclosure title="Pipeline artifacts and snapshot checksums" hint={`${m.sources.length} source artifacts, each with a SHA-256 · ${Object.keys(SNAPSHOT_FILES).length} snapshot files`}>
            <Card>
              <ol className="divide-y divide-border">
                {STAGES.map((s, i) => (
                  <li key={s.t} className="grid gap-2 px-5 py-3 md:grid-cols-[200px_minmax(0,1fr)]">
                    <span className="text-[13px] text-fg-2"><span className="num mr-2 text-faint">{i + 1}</span>{s.t}</span>
                    <div className="flex flex-wrap gap-1">{s.a.map((a) => <code key={a} className="rounded-md border border-border bg-surface-2 px-1.5 py-px text-[10.5px] text-muted">{a}</code>)}</div>
                  </li>
                ))}
              </ol>
            </Card>
            <Card className="overflow-hidden">
              <CardHeader title="Source artifacts" description={`Snapshot ${m.snapshotVersion} · schema ${m.schemaVersion} · generated ${new Date(m.generatedAt).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })} by ${m.generator}`} />
              <SimpleTable
                caption="Source artifact checksums"
                dense
                rows={m.sources}
                cols={[
                  { key: "p", header: "Artifact", cell: (r) => <code className="text-[11.5px] text-fg-2">{r.path}</code> },
                  { key: "h", header: "SHA-256", cell: (r) => <code className="text-[11px] text-faint" title={r.sha256}>{r.sha256.slice(0, 16)}…</code> },
                ]}
              />
            </Card>
          </Disclosure>
        </Section>
      </div>
    </Page>
  );
}

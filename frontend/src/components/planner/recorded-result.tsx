"use client";
import { useState } from "react";
import { Check, CircleDashed, FlaskConical, Info, X } from "lucide-react";
import type { Example, PlannerRef } from "./types";
import { PlanGraph } from "./plan-graph";
import { ScopeBadge, ScoreGauge } from "./status";
import { EvidenceSheet, RankedCard, ResultHeader, ScoreChip } from "./parts";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Notice, IntegrationPending } from "@/components/common/states";
import { Disclosure, Provenance } from "@/components/common/page";
import { fmt } from "@/lib/utils";

export function RecordedResult({ ex, refd }: { ex: Example; refd: PlannerRef }) {
  const [evidenceFor, setEvidenceFor] = useState<string | null>(null);
  const ev = ex.evaluation;
  const sc = ex.scope;
  if (!ev && !sc) {
    return (
      <Card>
        <IntegrationPending title="No recorded engine output for this initiative">
          “{ex.text}” is one of the demo initiatives in <code>src/initiative_engine.py</code>, but no evaluation run stored its output locally.
          A plan for it needs the live API (GPU) or a Supabase <code>initiatives</code> row. Nothing is estimated here.
        </IntegrationPending>
      </Card>
    );
  }
  const expT = new Set((ex.expected?.tasks ?? []).map((t) => String(t.id)));
  const expS = new Set((ex.expected?.skills ?? []).map((s) => String(s.id)));
  const tasks = ev ? ev.topTasks : sc ? [{ rank: 1, id: sc.topTask.id, name: sc.topTask.name }] : [];
  const skills = ev ? ev.topSkills : sc ? [{ rank: 1, id: sc.topSkill.id, name: sc.topSkill.name }] : [];
  const topScore = ev?.topTaskScore ?? sc?.topTaskScore ?? null;
  const status = sc?.predictedStatus;
  const links = (refd.edges[ex.id] ?? []).map((e) => ({ taskId: e.taskId, skillId: e.skillId, weight: Math.max(0.1, (e.affinity - 0.5) / 0.4), label: `map ${fmt.score(e.affinity)}` }));
  const missingT = ex.expected?.tasks.filter((t) => !tasks.some((x) => String(x.id) === String(t.id))).map((t) => t.name) ?? [];
  const missingS = ex.expected?.skills.filter((s) => !skills.some((x) => String(x.id) === String(s.id))).map((s) => s.name) ?? [];
  const evTask = evidenceFor ? tasks.find((t) => String(t.id) === evidenceFor) : undefined;

  return (
    <div className="rise space-y-5">
      <ResultHeader text={ex.text}>
        {status ? <ScopeBadge status={status} prefix="Predicted" /> : <Badge tone="unavailable"><CircleDashed /> Scope not recorded</Badge>}
        <ScoreChip score={topScore} />
      </ResultHeader>

      <Notice tone="partial" icon={<FlaskConical />} title="Recorded evaluation output — not a complete plan">
        The engine&apos;s genuine ranked output from the team&apos;s {ev ? "gold-set evaluation" : "scope test"} run. Per-item scores below rank 1 and engine-selected evidence were not recorded.
      </Notice>

      <Card className="overflow-hidden">
        <div className="flex items-baseline justify-between gap-3 px-5 pt-4.5">
          <h3 className="text-[15px] font-semibold tracking-tight text-fg">Initiative → tasks → skills</h3>
          <span className="hidden text-xs text-faint sm:inline">Hover a node to trace its links · select a task for evidence</span>
        </div>
        <PlanGraph
          height={460}
          onSelect={(id) => id?.startsWith("t:") && refd.taskEvidence[id.slice(2)]?.length && setEvidenceFor(id.slice(2))}
          g={{
            initiative: ex.text,
            tasks: tasks.filter((t) => t.id != null).map((t) => ({ id: String(t.id), name: t.name, rank: t.rank, score: t.rank === 1 ? topScore : null, sub: refd.tasks[String(t.id)]?.group, domainId: refd.tasks[String(t.id)]?.domainId })),
            skills: skills.filter((s) => s.id != null).map((s) => ({ id: Number(s.id), name: s.name, rank: s.rank, score: null, sub: refd.skills[String(s.id)]?.group, domainId: refd.skills[String(s.id)]?.domainId })),
            links,
          }}
        />
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <RankedCard
          title="Tasks"
          tone="task"
          hint={tasks.length > 1 ? `Top ${tasks.length}` : "Rank 1 recorded"}
          base="/taxonomy/tasks"
          onEvidence={setEvidenceFor}
          items={tasks.map((t) => ({
            rank: t.rank,
            id: t.id == null ? null : String(t.id),
            name: t.name,
            score: t.rank === 1 ? topScore : null,
            sub: t.id != null ? refd.tasks[String(t.id)]?.group : undefined,
            expected: ex.expected ? expT.has(String(t.id)) : null,
            evidenceCount: t.id != null ? (refd.taskEvidence[String(t.id)]?.length ?? 0) : 0,
          }))}
          footer={missingT.length ? <><span className="font-medium text-fg-2">Also in human labels:</span> {missingT.join(", ")}</> : undefined}
        />
        <RankedCard
          title="Skills"
          tone="skill"
          hint={skills.length > 1 ? `Top ${skills.length}` : "Rank 1 recorded"}
          base="/taxonomy/skills"
          items={skills.map((s) => ({ rank: s.rank, id: s.id == null ? null : String(s.id), name: s.name, score: null, sub: s.id != null ? refd.skills[String(s.id)]?.group : undefined, expected: ex.expected ? expS.has(String(s.id)) : null }))}
          footer={missingS.length ? <><span className="font-medium text-fg-2">Also in human labels:</span> {missingS.join(", ")}</> : undefined}
        />
      </div>

      <Disclosure title="Scope decision and scoring" hint="How the status was reached, and how this output compares with human labels">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            <ScoreGauge score={topScore} threshold={refd.threshold} above={sc?.tasksAboveThreshold} />
            <p className="text-xs leading-relaxed text-faint">Rule: {refd.scopeRule}.</p>
            {sc && (
              <Badge tone={sc.correct ? "verified" : "out"}>
                {sc.correct ? <Check /> : <X />} Expected {sc.expectedStatus.replace("_", " ")}
              </Badge>
            )}
            {ev?.weakMatch && <p className="text-xs text-partial">Weak match: the top task is below the threshold.</p>}
            {sc?.note && <p className="text-xs text-muted"><Info className="mr-1 inline size-3" />Test note: {sc.note}</p>}
          </div>
          {ev && (
            <div>
              <div className="mb-2 text-[13px] font-medium text-fg">Against human labels</div>
              <p className="mb-3 text-xs text-muted">Expected labels were remapped automatically to this taxonomy (reviewed: task {ex.expected?.reviewedRemap.task ?? "—"}, skill {ex.expected?.reviewedRemap.skill ?? "—"}).</p>
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-faint"><th className="py-1.5 text-left font-medium">k</th><th className="py-1.5 text-right font-medium">Task hit</th><th className="py-1.5 text-right font-medium">Task recall</th><th className="py-1.5 text-right font-medium">Skill hit</th><th className="py-1.5 text-right font-medium">Skill recall</th></tr>
                </thead>
                <tbody>
                  {[1, 3, 5].map((k) => (
                    <tr key={k} className="border-t border-border">
                      <td className="num py-1.5 text-muted">@{k}</td>
                      <td className="num py-1.5 text-right">{fmt.num(ev.metrics[`task_hit@${k}`])}</td>
                      <td className="num py-1.5 text-right text-muted">{fmt.num(ev.metrics[`task_R@${k}`])}</td>
                      <td className="num py-1.5 text-right">{fmt.num(ev.metrics[`skill_hit@${k}`])}</td>
                      <td className="num py-1.5 text-right text-muted">{fmt.num(ev.metrics[`skill_R@${k}`])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        <p className="text-xs leading-relaxed text-muted">
          Configuration: α = {refd.activeConfig.alpha}, co-occurrence weight {refd.activeConfig.coocWeight}, LLM decomposition {refd.activeConfig.llmDecomposition ? "on" : "off"}. Recorded:{" "}
          {ev ? "top-3 tasks and skills by name, the top task score, weak-match flag and P/R/hit@k" : "scope status, top task, top skill and its score"}. Not recorded: per-item scores below rank 1, the
          direct/via-task skill decomposition, engine-selected evidence and seniority mix. Task→skill edges in the graph are stored mapping affinities between the returned items, not engine decisions.
        </p>
        <Provenance sources={ev ? ["outputs/eval/gold_eval_per_initiative.csv", "outputs/gold_set_leiden.csv", "outputs/eval/test_queries_results.csv", "outputs/own_tasks/task_skill_mapping.csv"] : ["outputs/eval/test_queries_results.csv", "data/eval/test_queries.csv"]} />
      </Disclosure>

      <EvidenceSheet
        open={!!evTask}
        onOpenChange={(v) => !v && setEvidenceFor(null)}
        title={evTask?.name ?? ""}
        quotes={(evidenceFor ? refd.taskEvidence[evidenceFor] ?? [] : []).map((e) => ({ quote: e.quote, source: e.title, href: `/postings/${e.jobId}?taskTopic=${evidenceFor}`, grounded: true }))}
        note="Illustrative corpus evidence for this task topic, each quote found verbatim in its posting. It is not evidence the engine selected for this initiative."
      />
    </div>
  );
}

import type { Metadata } from "next";
import { Suspense } from "react";
import { Deck } from "@/components/present/deck";
import type { DeckData } from "@/components/present/types";
import { getRelIndex } from "@/lib/data/models";
import { loadSnapshot } from "@/lib/data/server";
import { skillTree, taskTree } from "@/lib/hierarchy";

export const metadata: Metadata = { title: "Presentation" };

export default async function PresentPage() {
  const [m, skills, tasks, ev, sen, ini, rel] = await Promise.all([
    loadSnapshot("manifest"), loadSnapshot("skills"), loadSnapshot("tasks"), loadSnapshot("evaluation"), loadSnapshot("seniority"), loadSnapshot("initiatives"), getRelIndex(),
  ]);
  const ac = ev.initiatives.activeConfig;
  const gold = ev.initiatives.goldSummary.find((r) => r.alpha === ac.alpha && r.cooc_weight === ac.coocWeight && r.dedupe === ac.dedupe && r.llm_decomposition === ac.llmDecomposition);
  const sel = ev.extraction.decisionSemantic.match(/SELECTED:\s*(.+)/)?.[1]?.trim();
  const tName = new Map(tasks.topics.map((t) => [t.id, t.name]));
  const sName = new Map(skills.topics.map((t) => [t.id, t.name]));
  const pairs = rel.strongest({ perTask: 1, metric: "affinity" }).filter((p) => p.shared >= 10).sort((a, b) => b.affinity - a.affinity).slice(0, 5);
  const testRows = ev.scope.results.filter((r) => r.query_id.startsWith("T"));
  const pickStatus = (s: "supported" | "partial" | "out_of_scope") => testRows.find((r) => r.expected_status === s && r.correct);
  const goldEx = ini.initiatives.find((e) => e.evaluation && e.scope?.correct && e.evaluation.metrics["task_hit@1"] === 1 && e.evaluation.metrics["skill_hit@1"] === 1);
  const data: DeckData = {
    counts: m.counts,
    snapshotVersion: m.snapshotVersion,
    skillDomains: skillTree(skills).map((d) => ({ id: d.id, name: d.name, statements: d.statements, topics: d.topics, req: d.isRequirement })),
    taskDomains: taskTree(tasks).map((d) => ({ id: d.id, name: d.name, statements: d.statements, topics: d.topics })),
    skillExamples: [...skills.topics].filter((t) => t.quality === "good" && !t.isRequirement).sort((a, b) => b.size - a.size).slice(0, 3).map((t) => ({ name: t.name, group: t.group, size: t.size })),
    taskExamples: [...tasks.topics].filter((t) => t.quality === "good").sort((a, b) => b.size - a.size).slice(0, 4).map((t) => ({ id: t.id, name: t.name, group: t.group, size: t.size })),
    pairs: pairs.map((p) => ({ task: tName.get(p.taskId) ?? p.taskId, skill: sName.get(p.skillId) ?? String(p.skillId), semantic: p.semantic, cooccurrence: p.cooccurrence, affinity: p.affinity, shared: p.shared })),
    extraction: [...ev.extraction.semantic].sort((a, b) => b.f1 - a.f1).map((r) => ({ method: r.method, f1: r.f1, ci: r.f1_ci, selected: r.method === sel })),
    clustering: ev.clustering.comparison.filter((r) => r.side === "skill_gemini").map((r) => ({ method: r.method, ari: r.stability_ari, silhouette: r.silhouette })),
    gold: { taskHit1: (gold?.["task_hit@1"] as number) ?? null, taskHit3: (gold?.["task_hit@3"] as number) ?? null, skillHit3: (gold?.["skill_hit@3"] as number) ?? null, skillHit5: (gold?.["skill_hit@5"] as number) ?? null },
    scope: {
      ...{ threeWay: ev.scope.report.test.threeWayAccuracy, inOut: ev.scope.report.test.inOutAccuracy, outCaught: ev.scope.report.test.outOfScopeCaught, auc: ev.scope.report.test.auc },
      threshold: ev.scope.threshold,
      n: testRows.length,
      examples: (["supported", "partial", "out_of_scope"] as const).map(pickStatus).filter((r) => r !== undefined).map((r) => ({ text: r.initiative, status: r.predicted_status, score: r.top_task_score, topTask: r.top_task })),
    },
    grounding: { task: ev.grounding.taskExact, taskTotal: ev.grounding.taskStatements, skill: ev.grounding.skillVerbatim, skillTotal: ev.grounding.skillStatements },
    seniority: {
      jsAccuracy: sen.summary.find((r) => r.model === "Skills only (Junior vs Senior)")?.accuracy ?? null,
      threeBand: sen.summary.find((r) => r.model === "Skills only (3 bands)")?.accuracy ?? null,
      title: sen.summary.find((r) => r.model === "Title keywords (3 bands)")?.accuracy ?? null,
      topSenior: [...sen.signals].filter((s) => s.postings >= 15).sort((a, b) => b.lift_senior - a.lift_senior).slice(0, 4).map((s) => ({ skill: s.skill, lift: s.lift_senior })),
    },
    esco: ev.reference.escoWeightedCoverage.gemini,
    recordedExample: goldEx?.evaluation ? { id: goldEx.id, text: goldEx.text, tasks: goldEx.evaluation.topTasks.map((t) => t.name), skills: goldEx.evaluation.topSkills.map((s) => s.name), score: goldEx.evaluation.topTaskScore, status: goldEx.scope?.predictedStatus ?? null } : null,
    fullPlansAvailable: ini.fullPlansAvailable,
    missing: m.missingCapabilities.filter((c) => c.id !== "supabase-remote"),
  };
  return (
    <Suspense>
      <Deck data={data} />
    </Suspense>
  );
}

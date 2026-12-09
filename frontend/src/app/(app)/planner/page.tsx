import type { Metadata } from "next";
import { Suspense } from "react";
import { Page } from "@/components/common/page";
import { Skeleton } from "@/components/ui/misc";
import { PlannerWorkspace } from "@/components/planner/workspace";
import type { PlannerRef } from "@/components/planner/types";
import { getRelIndex } from "@/lib/data/models";
import { loadSnapshot } from "@/lib/data/server";
import { decodeTaskStatements } from "@/lib/data/decode";

export const metadata: Metadata = { title: "Initiative Planner" };

export default async function PlannerPage() {
  const [ini, skills, tasks, ts, postings, ev, rel] = await Promise.all([
    loadSnapshot("initiatives"),
    loadSnapshot("skills"),
    loadSnapshot("tasks"),
    loadSnapshot("taskStatements"),
    loadSnapshot("postingsIndex"),
    loadSnapshot("evaluation"),
    getRelIndex(),
  ]);
  const title = new Map(postings.map((p) => [p.jobId, p.title]));
  const taskEvidence: PlannerRef["taskEvidence"] = {};
  for (const s of decodeTaskStatements(ts)) {
    const arr = (taskEvidence[s.taskId] ??= []);
    if (arr.length < 2 && s.grounding === "exact" && s.quote.length > 30 && s.quote.length < 160) arr.push({ text: s.text, quote: s.quote, jobId: s.jobId, title: title.get(s.jobId) ?? "" });
  }
  const edges: PlannerRef["edges"] = {};
  for (const e of ini.initiatives) {
    const tIds = (e.evaluation?.topTasks ?? (e.scope?.topTask.id ? [{ id: e.scope.topTask.id }] : [])).map((t) => String(t.id));
    const sIds = (e.evaluation?.topSkills ?? (e.scope?.topSkill.id != null ? [{ id: e.scope.topSkill.id }] : [])).map((s) => Number(s.id));
    const out: PlannerRef["edges"][string] = [];
    for (const sid of sIds) {
      // each returned skill joins the returned task with the highest stored mapping affinity
      const best = tIds.map((tid) => rel.pair(tid, sid)).filter((p) => p !== null).sort((a, b) => b.affinity - a.affinity)[0];
      if (best) out.push({ taskId: best.taskId, skillId: best.skillId, affinity: best.affinity });
    }
    edges[e.id] = out;
  }
  const ac = ev.initiatives.activeConfig;
  const gold = ev.initiatives.goldSummary.find((r) => r.alpha === ac.alpha && r.cooc_weight === ac.coocWeight && r.dedupe === ac.dedupe && r.llm_decomposition === ac.llmDecomposition);
  const refd: PlannerRef = {
    tasks: Object.fromEntries(tasks.topics.map((t) => [t.id, { name: t.name, group: t.group, domainId: t.domainId }])),
    skills: Object.fromEntries(skills.topics.map((t) => [String(t.id), { name: t.name, group: t.group, domainId: t.domainId, eligible: t.eligibleForInitiatives }])),
    taskEvidence,
    edges,
    threshold: ini.threshold,
    scopeRule: ev.scope.rule,
    activeConfig: ini.activeConfig,
    goldHeadline: { taskHit3: (gold?.["task_hit@3"] as number) ?? null, skillHit3: (gold?.["skill_hit@3"] as number) ?? null },
  };
  return (
    <Page wide>
      <div className="mx-auto mb-10 max-w-2xl text-center">
        <h1 className="text-[38px] leading-[1.06] font-semibold tracking-[-0.04em] text-fg sm:text-[48px]">Initiative Planner</h1>
        <p className="mx-auto mt-4 max-w-[54ch] text-[16px] leading-relaxed text-muted">
          Describe a piece of work. The engine finds the tasks it involves, the skills those tasks need, and the posting evidence behind them — and says plainly when the work falls outside what the postings cover.
        </p>
      </div>
      <Suspense fallback={<Skeleton className="mx-auto h-[160px] max-w-[860px] rounded-[30px]" />}>
        <PlannerWorkspace examples={ini.initiatives} refd={refd} />
      </Suspense>
    </Page>
  );
}

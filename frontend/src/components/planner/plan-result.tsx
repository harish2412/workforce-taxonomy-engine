"use client";
import { useState } from "react";
import { Database, Server } from "lucide-react";
import type { CanonicalPlan } from "@/schemas/plan";
import type { PlannerRef } from "./types";
import { PlanGraph } from "./plan-graph";
import { ScopeBadge, ScoreGauge } from "./status";
import { EvidenceSheet, RankedCard, ResultHeader, ScoreChip } from "./parts";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Meter } from "@/components/ui/misc";
import { Notice } from "@/components/common/states";
import { Disclosure } from "@/components/common/page";
import { fmt } from "@/lib/utils";

type Ev = CanonicalPlan["tasks"][number]["evidence"];

/** A complete plan from the live API or a Supabase row. Every number shown comes from the response. */
export function PlanResult({ plan, refd }: { plan: CanonicalPlan; refd: PlannerRef }) {
  const [open, setOpen] = useState<{ title: string; items: Ev } | null>(null);
  const maxScore = Math.max(...plan.skills.map((s) => s.score ?? 0), 0.0001);
  const showTask = (id: string) => {
    const t = plan.tasks.find((x) => x.id === id);
    if (t) setOpen({ title: t.name, items: t.evidence });
  };
  const showSkill = (id: string) => {
    const s = plan.skills.find((x) => String(x.id) === id);
    if (s) setOpen({ title: s.name, items: s.evidence });
  };
  return (
    <div className="rise space-y-5">
      <ResultHeader text={plan.initiative}>
        <ScopeBadge status={plan.status} />
        <ScoreChip score={plan.topTaskScore} />
      </ResultHeader>

      <Notice tone="verified" icon={plan.origin === "live-api" ? <Server /> : <Database />} title={plan.origin === "live-api" ? "Live plan from the inference API" : "Cached plan from Supabase"}>
        Complete engine response: per-item scores, skill decomposition into direct and via-task components, and grounded evidence.
        {plan.phrases.length > 0 && <> Decomposed phrases: {plan.phrases.map((p) => `“${p}”`).join(", ")}.</>}
      </Notice>

      <Card className="overflow-hidden">
        <div className="flex items-baseline justify-between gap-3 px-5 pt-4.5">
          <h3 className="text-[15px] font-semibold tracking-tight text-fg">Initiative → tasks → skills</h3>
          <span className="hidden text-xs text-faint sm:inline">Each skill attaches to the task that contributed most to it</span>
        </div>
        <PlanGraph
          height={480}
          onSelect={(id) => (id?.startsWith("t:") ? showTask(id.slice(2)) : id?.startsWith("s:") ? showSkill(id.slice(2)) : undefined)}
          g={{
            initiative: plan.initiative,
            tasks: plan.tasks.map((t) => ({ id: t.id, name: t.name, rank: t.rank, score: t.score, sub: refd.tasks[t.id]?.group, domainId: refd.tasks[t.id]?.domainId })),
            skills: plan.skills.map((s) => ({ id: s.id, name: s.name, rank: s.rank, score: s.score, sub: s.group ?? refd.skills[String(s.id)]?.group, domainId: refd.skills[String(s.id)]?.domainId })),
            links: plan.skills.filter((s) => s.linkedTaskId).map((s) => ({ taskId: s.linkedTaskId!, skillId: s.id, weight: (s.viaTasks ?? 0) / maxScore, label: `via ${fmt.score(s.viaTasks)}` })),
          }}
        />
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <RankedCard
          title={`Tasks (${plan.tasks.length})`}
          tone="task"
          base="/taxonomy/tasks"
          onEvidence={showTask}
          items={plan.tasks.map((t) => ({ rank: t.rank, id: t.id, name: t.name, score: t.score, sub: refd.tasks[t.id]?.group, evidenceCount: t.evidence.length }))}
        />
        <RankedCard
          title={`Skills (${plan.skills.length})`}
          tone="skill"
          hint="direct match + support via tasks"
          base="/taxonomy/skills"
          onEvidence={showSkill}
          items={plan.skills.map((s) => ({
            rank: s.rank,
            id: String(s.id),
            name: s.name,
            score: s.score,
            evidenceCount: s.evidence.length,
            detail: (
              <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-faint">
                <span className="num">direct {fmt.score(s.direct)}</span>
                <span className="num">via tasks {fmt.score(s.viaTasks)}</span>
                {s.linkedTask && <span>via {s.linkedTask}</span>}
              </div>
            ),
          }))}
        />
      </div>

      <Disclosure title="Scope decision and seniority" hint="The score the scope status rests on, and the seniority mix returned by the engine">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            <ScoreGauge score={plan.topTaskScore} threshold={refd.threshold} above={plan.tasks.filter((t) => (t.score ?? 0) >= refd.threshold).length} />
            {plan.weakMatch && <p className="text-xs text-partial">Weak match: the top task is below the threshold.</p>}
            <p className="text-xs text-faint">Rule: {refd.scopeRule}.</p>
          </div>
          {plan.seniority && (
            <div className="space-y-2">
              <div className="text-[13px] font-medium text-fg">Seniority mix</div>
              {Object.entries(plan.seniority).map(([k, v]) => (
                <div key={k} className="grid grid-cols-[70px_1fr_40px] items-center gap-2 text-xs">
                  <span className="text-muted capitalize">{k}</span>
                  <Meter value={v} color="var(--accent)" label={k} />
                  <span className="num text-right">{fmt.pct0(v)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </Disclosure>

      <EvidenceSheet
        open={!!open}
        onOpenChange={(v) => !v && setOpen(null)}
        title={open?.title ?? ""}
        quotes={(open?.items ?? []).map((e) => ({
          quote: e.quote ?? e.text ?? "",
          source: [e.postingTitle, e.nPostings != null ? `${e.nPostings} postings` : null].filter(Boolean).join(" · ") || undefined,
          grounded: e.grounded === true,
          href: e.postingId && /^\d+$/.test(e.postingId) ? `/postings/${e.postingId}` : undefined,
        }))}
        note="Evidence returned by the engine with this plan."
      />
    </div>
  );
}

export function PlanSourceBadge({ origin }: { origin: CanonicalPlan["origin"] }) {
  return <Badge tone="verified">{origin === "live-api" ? "live API" : "Supabase"}</Badge>;
}

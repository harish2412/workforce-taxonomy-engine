"use client";
import Link from "next/link";
import { useMemo } from "react";
import { ArrowRight, X } from "lucide-react";
import type { Pair, RelIndex } from "@/lib/relationships";
import { REL_METRICS } from "@/lib/relationships";
import type { EntityMeta } from "./types";
import { useSnapshot } from "@/lib/data/client";
import { Badge } from "@/components/ui/badge";
import { Meter, SectionLabel, Skeleton } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export function PairInspector({ pair, rel, task, skill, onClose }: { pair: Pair; rel: RelIndex; task: EntityMeta; skill: EntityMeta; onClose?: () => void }) {
  const postings = useSnapshot("postingsIndex");
  const shared = useMemo(
    () => (postings.data ?? []).filter((p) => p.taskTopics.includes(pair.taskId) && p.skillTopics.includes(pair.skillId)),
    [postings.data, pair],
  );
  const [semLo, semHi] = useMemo(() => rel.range("semantic"), [rel]);
  const [, cHi] = useMemo(() => rel.range("cooccurrence"), [rel]);
  const tp = rel.r.taskPostings[pair.ti];
  const sp = rel.r.skillPostings[pair.sj];
  const rows: { k: keyof typeof REL_METRICS; v: number; max: number; color: string }[] = [
    { k: "semantic", v: pair.semantic, max: 1, color: "var(--semantic)" },
    { k: "cooccurrence", v: pair.cooccurrence, max: cHi, color: "var(--partial)" },
    { k: "affinity", v: pair.affinity, max: 1, color: "var(--accent)" },
  ];
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-start justify-between gap-2 border-b border-border px-5 pb-4">
        <div className="min-w-0">
          <div className="space-y-1">
            <Link href={`/taxonomy/tasks/${task.id}`} className="block text-[15px] leading-snug font-medium text-task hover:underline">{task.name}</Link>
            <div className="flex items-center gap-1 text-2xs text-faint"><ArrowRight className="size-3" /> requires</div>
            <Link href={`/taxonomy/skills/${skill.id}`} className="block text-[15px] leading-snug font-medium text-skill hover:underline">{skill.name}</Link>
          </div>
        </div>
        {onClose && <button onClick={onClose} aria-label="Clear selection" className="rounded p-0.5 text-faint hover:bg-surface-3 hover:text-fg"><X className="size-3.5" /></button>}
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5">
        <div className="flex flex-wrap gap-1.5">
          <Badge tone="neutral" className="num">rank {pair.rank} of {rel.r.skillIds.length} for this task</Badge>
          <Badge tone="neutral" className="num">{pair.shared} shared postings</Badge>
        </div>
        <section className="space-y-3">
          {rows.map((r) => (
            <div key={r.k}>
              <div className="mb-1 flex items-baseline justify-between text-xs">
                <span className="text-fg-2">{REL_METRICS[r.k].label}</span>
                <span className="num text-fg">{fmt.score(r.v)}</span>
              </div>
              <Meter value={r.v} max={r.max} color={r.color} label={REL_METRICS[r.k].label} />
              <p className="mt-1 text-2xs leading-relaxed text-faint">{REL_METRICS[r.k].explain}</p>
            </div>
          ))}
        </section>
        <section className="rounded-md border border-border bg-surface-2 p-3 text-2xs leading-relaxed text-muted">
          <div className="mb-1 font-semibold text-fg-2">How the stored affinity is formed</div>
          <code className="num block text-fg-2">affinity = 0.5 · semantic + 0.5 · rescale(co-occ)</code>
          <span className="mt-1 block">
            Co-occurrence is rescaled onto the semantic range [{fmt.score(semLo)}, {fmt.score(semHi)}] before mixing. Values shown are read from
            <code className="mx-1">task_skill_mapping.csv</code>; this interface does not recompute them.
          </span>
        </section>
        <section>
          <SectionLabel className="mb-2">Posting support</SectionLabel>
          <div className="mb-2 grid grid-cols-3 gap-2 text-center">
            {[
              { l: "task postings", v: tp },
              { l: "skill postings", v: sp },
              { l: "both", v: pair.shared },
            ].map((x) => (
              <div key={x.l} className="rounded-md border border-border px-2 py-1.5">
                <div className="num text-sm text-fg">{fmt.int(x.v)}</div>
                <div className="text-2xs text-faint">{x.l}</div>
              </div>
            ))}
          </div>
          {postings.isLoading ? (
            <Skeleton className="h-24" />
          ) : shared.length ? (
            <ul className="divide-y divide-border rounded-md border border-border">
              {shared.slice(0, 10).map((p) => (
                <li key={p.jobId}>
                  <Link href={`/postings/${p.jobId}?skill=${pair.skillId}&taskTopic=${pair.taskId}`} className="block px-2.5 py-1.5 text-xs hover:bg-surface-2">
                    <span className="block truncate text-fg-2">{p.title}</span>
                    <span className="block truncate text-2xs text-faint">{p.family}</span>
                  </Link>
                </li>
              ))}
              {shared.length > 10 && <li className="px-2.5 py-1.5 text-2xs text-faint">+ {shared.length - 10} more</li>}
            </ul>
          ) : (
            <p className="text-xs text-muted">No posting contains both topics: this link is purely semantic.</p>
          )}
        </section>
      </div>
    </div>
  );
}

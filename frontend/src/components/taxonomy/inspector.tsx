"use client";
import Link from "next/link";
import { ArrowUpRight, ChevronRight, X } from "lucide-react";
import type { TaxonomyModel, TaxTopic } from "@/lib/taxonomy-view";
import { Badge, Dot } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Meter, SectionLabel } from "@/components/ui/misc";
import { InfoTip } from "@/components/common/page";
import { QualityBadge } from "./quality";
import { domainColor } from "@/lib/colors";
import { fmt } from "@/lib/utils";

export function TopicInspector({ topic, model, onClose }: { topic: TaxTopic; model: TaxonomyModel; onClose?: () => void }) {
  const isSkill = model.side === "skill";
  const other = isSkill ? "task" : "skill";
  const base = isSkill ? "/taxonomy/skills" : "/taxonomy/tasks";
  const otherBase = isSkill ? "/taxonomy/tasks" : "/taxonomy/skills";
  const color = domainColor(topic.domainId, model.requirementDomains.includes(topic.domainId));
  const maxFam = Math.max(1, ...topic.families.map((f) => f.count));
  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-border px-5 pb-4">
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 flex-wrap items-center gap-1 text-2xs text-muted">
            <Dot color={color} />
            <span className="truncate">{topic.domain}</span>
            <ChevronRight className="size-3 text-faint" />
            <span className="truncate">{topic.group}</span>
          </div>
          {onClose && (
            <button onClick={onClose} aria-label="Close inspector" className="rounded p-0.5 text-faint hover:bg-surface-3 hover:text-fg">
              <X className="size-3.5" />
            </button>
          )}
        </div>
        <h2 className="mt-2 text-[19px] leading-snug font-semibold tracking-tight text-fg">{topic.name}</h2>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <Badge tone={isSkill ? "skill" : "task"} className="num">{isSkill ? `skill #${topic.id}` : topic.id}</Badge>
          <QualityBadge quality={topic.quality} />
          {topic.isRequirement && <Badge tone="outline" title="Degrees, licences, experience: kept for browsing, excluded from initiative plans.">Requirement · excluded from plans</Badge>}
        </div>
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5">
        {topic.description && <p className="text-[13px] leading-relaxed text-fg-2">{topic.description}</p>}
        <div className="grid grid-cols-3 gap-2">
          {[
            { l: "Statements", v: fmt.int(topic.size) },
            { l: "Postings", v: fmt.int(topic.postings) },
            { l: `${topic.refLabel} ≥ 0.7`, v: fmt.pct0(topic.refCoverage) },
          ].map((s) => (
            <div key={s.l} className="rounded-2xl border border-border bg-surface-2 px-3 py-2.5">
              <div className="text-2xs text-muted">{s.l}</div>
              <div className="num mt-0.5 text-sm text-fg">{s.v}</div>
            </div>
          ))}
        </div>

        <section>
          <SectionLabel className="mb-2">Representative statements</SectionLabel>
          {topic.examples.length ? (
            <ul className="space-y-1.5">
              {topic.examples.slice(0, 5).map((e) => (
                <li key={e} className="rounded-md border-l-2 bg-surface-2 py-1.5 pr-2 pl-2.5 text-xs leading-relaxed text-fg-2" style={{ borderColor: color }}>
                  {e}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted">No statements available.</p>
          )}
        </section>

        <section>
          <SectionLabel className="mb-2 flex items-center gap-1.5">
            Strongest linked {other}s
            <InfoTip>Ranked by the final task–skill affinity the initiative engine uses (semantic + co-occurrence).</InfoTip>
          </SectionLabel>
          {topic.related.length ? (
            <ul className="space-y-1">
              {topic.related.map((r) => (
                <li key={r.id}>
                  <Link href={`${otherBase}/${r.id}`} className="group flex items-center gap-2 rounded px-1 py-1 text-xs hover:bg-surface-2">
                    <span className="min-w-0 flex-1 truncate text-fg-2 group-hover:text-fg">{r.name}</span>
                    <span className="num text-2xs text-faint">{r.shared} shared</span>
                    <span className="num w-11 text-right text-fg">{fmt.score(r.affinity)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted">{topic.isRequirement ? "Requirement topics are not part of the task–skill mapping." : "No mapped pairs."}</p>
          )}
        </section>

        <section>
          <SectionLabel className="mb-2">Job families</SectionLabel>
          {topic.families.length ? (
            <ul className="space-y-1.5">
              {topic.families.map((f) => (
                <li key={f.family} className="grid grid-cols-[1fr_80px_28px] items-center gap-2 text-xs">
                  <span className="truncate text-fg-2">{f.family}</span>
                  <Meter value={f.count} max={maxFam} color={isSkill ? "var(--skill)" : "var(--task)"} label={f.family} />
                  <span className="num text-right text-muted">{f.count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-muted">Unavailable.</p>
          )}
        </section>

        {topic.refNearest.length > 0 && (
          <section>
            <SectionLabel className="mb-2">Nearest {topic.refLabel} concepts</SectionLabel>
            <div className="flex flex-wrap gap-1">
              {topic.refNearest.slice(0, 4).map((n) => (
                <Badge key={n} tone="neutral" className="max-w-full truncate">{n}</Badge>
              ))}
            </div>
          </section>
        )}
      </div>
      <div className="border-t border-border p-3">
        <Button asChild variant="secondary" className="w-full">
          <Link href={`${base}/${topic.id}`}>Open topic detail <ArrowUpRight /></Link>
        </Button>
      </div>
    </div>
  );
}

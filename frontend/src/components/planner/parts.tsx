"use client";
import Link from "next/link";
import type { ReactNode } from "react";
import { BadgeCheck, Check, Quote } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Sheet } from "@/components/ui/dialog";
import { cn, fmt } from "@/lib/utils";

export interface RankedItem {
  rank: number;
  id: string | null;
  name: string;
  score: number | null;
  sub?: string;
  /** null: no human labels exist for this initiative */
  expected?: boolean | null;
  detail?: ReactNode;
  evidenceCount?: number;
}

/** Ranked tasks or skills. Evidence opens in the contextual drawer rather than crowding the list. */
export function RankedCard({
  title,
  hint,
  tone,
  items,
  base,
  onEvidence,
  footer,
}: {
  title: string;
  hint?: ReactNode;
  tone: "task" | "skill";
  items: RankedItem[];
  base: string;
  onEvidence?: (id: string) => void;
  footer?: ReactNode;
}) {
  return (
    <Card className="overflow-hidden">
      <div className="flex items-baseline justify-between gap-3 px-5 pt-4.5 pb-2">
        <h3 className="text-[15px] font-semibold tracking-tight text-fg">{title}</h3>
        {hint ? <span className="text-xs text-faint">{hint}</span> : null}
      </div>
      <ol className="px-2 pb-2">
        {items.map((it) => (
          <li key={`${it.rank}-${it.name}`} className="flex items-start gap-3 rounded-2xl px-3 py-3 transition-colors hover:bg-surface-2">
            <span className={cn("num mt-px flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold", tone === "task" ? "bg-task/15 text-task" : "bg-skill/15 text-skill")}>{it.rank}</span>
            <div className="min-w-0 flex-1">
              {it.id ? (
                <Link href={`${base}/${it.id}`} className="text-[14px] leading-snug font-medium text-fg transition-colors hover:text-accent">
                  {it.name}
                </Link>
              ) : (
                <span className="text-[14px] font-medium text-fg">{it.name}</span>
              )}
              {it.sub && <div className="mt-0.5 text-xs text-faint">{it.sub}</div>}
              {it.detail}
              {onEvidence && it.id && (it.evidenceCount ?? 0) > 0 && (
                <button type="button" onClick={() => onEvidence(it.id!)} className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-2 px-2.5 py-1 text-xs text-muted transition-colors hover:border-border-strong hover:text-fg">
                  <Quote className="size-3" /> Evidence · {it.evidenceCount}
                </button>
              )}
            </div>
            {it.expected === true && <Check className="mt-1 size-4 text-verified" aria-label="In human labels" />}
            <span className="num mt-0.5 text-[13px] text-muted" title={it.score == null ? "Per-item score not recorded for this rank" : "Score"}>
              {fmt.score(it.score)}
            </span>
          </li>
        ))}
      </ol>
      {footer ? <div className="border-t border-border px-5 py-3 text-xs text-muted">{footer}</div> : null}
    </Card>
  );
}

export interface EvidenceQuote {
  quote: string;
  source?: string;
  href?: string;
  grounded?: boolean;
}

export function EvidenceSheet({ open, onOpenChange, title, quotes, note }: { open: boolean; onOpenChange: (v: boolean) => void; title: string; quotes: EvidenceQuote[]; note?: ReactNode }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Supporting evidence">
      <div className="space-y-4 px-5 pb-6">
        <h3 className="text-[17px] leading-snug font-semibold tracking-tight text-fg">{title}</h3>
        {quotes.length ? (
          <ul className="space-y-3">
            {quotes.map((q, i) => (
              <li key={i} className="rounded-2xl border border-border bg-surface-2 p-4">
                <p className="text-[14px] leading-relaxed text-fg-2">“{q.quote}”</p>
                <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-faint">
                  {q.source && <span>{q.source}</span>}
                  {q.grounded && (
                    <span className="inline-flex items-center gap-1 text-verified">
                      <BadgeCheck className="size-3.5" /> found in posting
                    </span>
                  )}
                  {q.href && (
                    <Link href={q.href} className="text-accent hover:underline">
                      Open posting
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-[13px] text-muted">No evidence was returned for this item.</p>
        )}
        {note ? <p className="text-xs leading-relaxed text-faint">{note}</p> : null}
      </div>
    </Sheet>
  );
}

export function ResultHeader({ text, children }: { text: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
      <div className="min-w-0">
        <div className="text-[13px] text-muted">Initiative</div>
        <h2 className="mt-1 max-w-3xl text-[22px] leading-snug font-semibold tracking-[-0.02em] text-fg">{text}</h2>
      </div>
      {children ? <div className="flex shrink-0 flex-wrap items-center gap-2">{children}</div> : null}
    </div>
  );
}

export function ScoreChip({ score, label = "Top task score" }: { score: number | null; label?: string }) {
  return (
    <span className="glass inline-flex h-8 items-center gap-2 rounded-full px-3.5 text-xs text-muted">
      {label} <span className="num text-[14px] font-semibold text-fg">{fmt.score(score)}</span>
    </span>
  );
}

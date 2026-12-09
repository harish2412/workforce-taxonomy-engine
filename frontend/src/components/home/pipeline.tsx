"use client";
import { useState } from "react";
import { Cpu, FileText, GitFork, Layers3, ScanSearch, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export interface Stage {
  id: string;
  title: string;
  metric: string;
  detail: string;
}
const ICONS: Record<string, LucideIcon> = { collect: FileText, extract: ScanSearch, embed: Cpu, cluster: Layers3, connect: GitFork };

/** Five-stage pipeline. Selecting a stage reveals what it does and what it produced. */
export function Pipeline({ stages }: { stages: Stage[] }) {
  const [i, setI] = useState(0);
  const s = stages[i]!;
  return (
    <div>
      <div role="tablist" aria-label="Pipeline stages" className="relative grid grid-cols-5 gap-2">
        <div aria-hidden className="absolute top-7 right-[10%] left-[10%] h-px bg-gradient-to-r from-transparent via-border-strong to-transparent" />
        <div aria-hidden className="absolute top-7 left-[10%] h-px bg-gradient-to-r from-accent to-task transition-[width] duration-500 ease-out" style={{ width: `${(i / (stages.length - 1)) * 80}%` }} />
        {stages.map((st, k) => {
          const Icon = ICONS[st.id] ?? FileText;
          const on = k === i;
          const done = k < i;
          return (
            <button
              key={st.id}
              role="tab"
              aria-selected={on}
              aria-controls="pipeline-detail"
              onClick={() => setI(k)}
              onMouseEnter={() => setI(k)}
              className="group relative flex flex-col items-center gap-3 rounded-2xl pb-2 text-center outline-none"
            >
              <span
                className={cn(
                  "relative flex size-14 items-center justify-center rounded-full border transition-all duration-300",
                  on ? "scale-105 border-transparent bg-[linear-gradient(135deg,var(--accent),var(--accent-2))] text-white shadow-[0_10px_30px_-8px_color-mix(in_oklab,var(--accent)_70%,transparent)]" : done ? "border-accent/40 bg-raised text-accent" : "border-border bg-raised text-muted group-hover:text-fg",
                )}
              >
                <Icon className="size-5" strokeWidth={1.75} />
              </span>
              <span className={cn("text-[14px] font-medium transition-colors", on ? "text-fg" : "text-muted group-hover:text-fg-2")}>{st.title}</span>
            </button>
          );
        })}
      </div>
      <div id="pipeline-detail" role="tabpanel" aria-live="polite" className="mx-auto mt-6 max-w-2xl text-center">
        <div key={s.id} className="rise">
          <div className="num text-[22px] font-semibold tracking-[-0.02em] text-fg">{s.metric}</div>
          <p className="mx-auto mt-2 max-w-[56ch] text-[15px] leading-relaxed text-muted">{s.detail}</p>
        </div>
      </div>
    </div>
  );
}

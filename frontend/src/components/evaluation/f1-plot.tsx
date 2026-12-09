import type { ExtractorRow } from "@/schemas/snapshot";
import { Tip } from "@/components/ui/tooltip";
import { cn, fmt } from "@/lib/utils";

function ci(s: string): [number, number] | null {
  const m = s.match(/(-?\d*\.?\d+)\s*[-–]\s*(-?\d*\.?\d+)/);
  return m ? [Number(m[1]), Number(m[2])] : null;
}

/** F1 point estimates with 95% bootstrap intervals, on a shared 0–1 axis. */
export function F1Plot({ rows, selected }: { rows: ExtractorRow[]; selected: string }) {
  const sorted = [...rows].sort((a, b) => b.f1 - a.f1);
  const lo = Math.max(0, Math.floor(Math.min(...sorted.map((r) => ci(r.f1_ci)?.[0] ?? r.f1)) * 10) / 10 - 0.05);
  const x = (v: number) => `${((v - lo) / (1 - lo)) * 100}%`;
  return (
    <div>
      <ul className="space-y-2">
        {sorted.map((r) => {
          const c = ci(r.f1_ci);
          const sel = r.method === selected;
          return (
            <li key={r.method} className="grid grid-cols-[minmax(0,240px)_1fr_56px] items-center gap-3 text-xs">
              <span className={cn("truncate", sel ? "font-medium text-fg" : "text-fg-2")} title={r.method}>{r.method}{!r.eligible && <span className="ml-1 text-2xs text-faint">(ineligible)</span>}</span>
              <Tip content={<div className="num">P {fmt.score(r.precision)} [{r.precision_ci}] · R {fmt.score(r.recall)} [{r.recall_ci}] · F1 {fmt.score(r.f1)} [{r.f1_ci}] · {r.skills_per_posting.toFixed(1)} skills/posting</div>}>
                <span className="relative block h-5">
                  <span className="absolute top-1/2 h-px w-full bg-border" />
                  {c && <span className="absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full" style={{ left: x(c[0]), width: `calc(${x(c[1])} - ${x(c[0])})`, background: sel ? "var(--accent)" : "var(--border-strong)" }} />}
                  <span className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface" style={{ left: x(r.f1), background: sel ? "var(--accent)" : "var(--muted)" }} />
                </span>
              </Tip>
              <span className="num text-right text-fg">{fmt.score(r.f1)}</span>
            </li>
          );
        })}
      </ul>
      <div className="num mt-1 grid grid-cols-[minmax(0,240px)_1fr_56px] gap-3 text-2xs text-faint">
        <span />
        <span className="flex justify-between"><span>{lo.toFixed(2)}</span><span>F1 with 95% interval</span><span>1.00</span></span>
        <span />
      </div>
    </div>
  );
}

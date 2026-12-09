import { Badge } from "@/components/ui/badge";
import { Tip } from "@/components/ui/tooltip";
import { SCOPE_META, type ScopeStatus } from "@/lib/status";
import { fmt } from "@/lib/utils";

export function ScopeBadge({ status, prefix }: { status: ScopeStatus; prefix?: string }) {
  const m = SCOPE_META[status];
  return (
    <Tip content={m.explain}>
      <span>
        <Badge tone={m.tone}>
          <span aria-hidden>{m.glyph}</span>
          {prefix ? `${prefix} ` : ""}
          {m.label}
        </Badge>
      </span>
    </Tip>
  );
}

/** Top-task score against the weak-match threshold: the single number the scope decision rests on. */
export function ScoreGauge({ score, threshold, above }: { score: number | null; threshold: number; above?: number | null }) {
  const lo = 0.2,
    hi = 0.9;
  const x = (v: number) => `${Math.max(0, Math.min(1, (v - lo) / (hi - lo))) * 100}%`;
  const ok = typeof score === "number";
  return (
    <div>
      <div className="flex items-baseline justify-between text-xs">
        <span className="text-muted">Top task score</span>
        <span className="num text-lg font-medium text-fg">{fmt.score(score)}</span>
      </div>
      <div className="relative mt-2 h-2 rounded-full bg-surface-3">
        <div className="absolute inset-y-0 left-0 rounded-l-full bg-out/25" style={{ width: x(threshold) }} />
        <div className="absolute top-1/2 h-4 w-px -translate-y-1/2 bg-fg-2" style={{ left: x(threshold) }} />
        {ok && <div className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-accent shadow" style={{ left: x(score) }} />}
      </div>
      <div className="num mt-1.5 flex justify-between text-2xs text-faint">
        <span>{lo.toFixed(1)}</span>
        <span>weak-match threshold {threshold.toFixed(3)}</span>
        <span>{hi.toFixed(1)}</span>
      </div>
      {above !== undefined && above !== null && <div className="mt-2 text-xs text-muted"><span className="num text-fg">{above}</span> of the top-5 tasks reach the threshold.</div>}
    </div>
  );
}

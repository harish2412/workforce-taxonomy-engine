"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { domainColor } from "@/lib/colors";
import { fmt } from "@/lib/utils";

export interface NetDomain {
  id: string;
  name: string;
  statements: number;
  topics: number;
  req: boolean;
  groups: { id: string; name: string; statements: number; topics: number[] }[];
}

const C = 300;
const R = [0, 112, 198, 262];
// Rounded so the server and the browser compute the same coordinates. Their Math.sin and Math.cos can differ in
// the last digit, which makes React report a hydration mismatch.
const round = (v: number) => Math.round(v * 100) / 100;
const polar = (a: number, r: number) => [round(C + r * Math.cos(a - Math.PI / 2)), round(C + r * Math.sin(a - Math.PI / 2))] as const;
/** Radial link: a cubic curve that leaves and arrives along the radius, as in a radial dendrogram. */
function link(a0: number, r0: number, a1: number, r1: number) {
  const m = (r0 + r1) / 2;
  const [x0, y0] = polar(a0, r0);
  const [c1x, c1y] = polar(a0, m);
  const [c2x, c2y] = polar(a1, m);
  const [x1, y1] = polar(a1, r1);
  return `M${x0.toFixed(1)},${y0.toFixed(1)} C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)}`;
}

function radialLayout(domains: NetDomain[]) {
  const total = domains.reduce((n, d) => n + d.topics, 0);
  const gap = 0.05;
  const step = (Math.PI * 2 - gap * domains.length) / total;
  const out = [];
  let a = gap / 2;
  for (const [di, d] of domains.entries()) {
    const a0 = a;
    const groups = [];
    for (const g of d.groups) {
      const ga0 = a;
      const topics = g.topics.map((size, k) => ({ a: ga0 + step * (k + 0.5), size }));
      a += step * g.topics.length;
      groups.push({ ...g, a: (ga0 + a) / 2, topics });
    }
    out.push({ ...d, a: (a0 + a) / 2, groups, di });
    a += gap;
  }
  return out;
}

/**
 * Radial preview of the real skill taxonomy: domain → group → topic. Angles are allocated per topic, so every
 * topic occupies the same arc; node areas follow statement counts. Drawn once on load, then interactive.
 */
export function TaxonomyNetwork({ domains }: { domains: NetDomain[] }) {
  const [hover, setHover] = useState<string | null>(null);
  const layout = useMemo(() => radialLayout(domains), [domains]);
  const active = layout.find((d) => d.id === hover);
  const total = domains.reduce((a, d) => a + d.statements, 0);

  return (
    <div className="mx-auto w-full max-w-[560px]">
      <div className="relative aspect-square w-full">
      <svg viewBox="0 0 600 600" className="size-full overflow-visible" role="group" aria-label={`Skill taxonomy: ${domains.length} domains, ${domains.reduce((a, d) => a + d.groups.length, 0)} groups and ${domains.reduce((a, d) => a + d.topics, 0)} topics`}>
        <defs>
          <radialGradient id="net-core" cx="50%" cy="50%" r="50%">
            <stop offset="0" stopColor="var(--accent)" stopOpacity="0.35" />
            <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx={C} cy={C} r={150} fill="url(#net-core)" />
        {[R[1], R[2], R[3]].map((r) => (
          <circle key={r} cx={C} cy={C} r={r} fill="none" stroke="var(--border)" strokeDasharray="2 5" />
        ))}
        {layout.map((d) => {
          const col = domainColor(d.id, d.req);
          const dim = hover && hover !== d.id;
          const delay = d.di * 70;
          return (
            <g key={d.id} style={{ opacity: dim ? 0.18 : 1, transition: "opacity 300ms ease" }}>
              <path d={link(d.a, 26, d.a, R[1]!)} stroke={col} strokeOpacity={0.55} strokeWidth={1.6} fill="none" pathLength={100} strokeDasharray="100" style={{ animation: `draw 900ms ${delay}ms cubic-bezier(.22,1,.36,1) both`, ["--len" as string]: 100 }} />
              {d.groups.map((g, gi) => (
                <g key={g.id}>
                  <path d={link(d.a, R[1]!, g.a, R[2]!)} stroke={col} strokeOpacity={0.4} strokeWidth={1.1} fill="none" pathLength={100} strokeDasharray="100" style={{ animation: `draw 900ms ${300 + delay + gi * 30}ms cubic-bezier(.22,1,.36,1) both`, ["--len" as string]: 100 }} />
                  {g.topics.map((t, ti) => (
                    <path key={ti} d={link(g.a, R[2]!, t.a, R[3]!)} stroke={col} strokeOpacity={0.22} strokeWidth={0.8} fill="none" pathLength={100} strokeDasharray="100" style={{ animation: `draw 800ms ${700 + delay}ms cubic-bezier(.22,1,.36,1) both`, ["--len" as string]: 100 }} />
                  ))}
                  {g.topics.map((t, ti) => {
                    const [x, y] = polar(t.a, R[3]!);
                    return <circle key={`c${ti}`} cx={x} cy={y} r={1.6 + Math.sqrt(t.size) / 7} fill={col} fillOpacity={0.85} style={{ transformOrigin: `${x}px ${y}px`, animation: `pop 500ms ${1000 + delay}ms cubic-bezier(.22,1,.36,1) both` }} />;
                  })}
                  {(() => {
                    const [x, y] = polar(g.a, R[2]!);
                    return <circle cx={x} cy={y} r={3 + Math.sqrt(g.statements) / 5} fill="var(--raised)" stroke={col} strokeWidth={1.6} style={{ transformOrigin: `${x}px ${y}px`, animation: `pop 500ms ${650 + delay}ms cubic-bezier(.22,1,.36,1) both` }}><title>{`${g.name} · ${g.topics.length} topics`}</title></circle>;
                  })()}
                </g>
              ))}
              {(() => {
                const [x, y] = polar(d.a, R[1]!);
                const r = 7 + Math.sqrt(d.statements) / 5;
                return (
                  <Link
                    href={`/taxonomy?side=skills&domain=${d.id}`}
                    aria-label={`${d.name}: ${d.topics} topics, ${fmt.int(d.statements)} statements`}
                    onMouseEnter={() => setHover(d.id)}
                    onMouseLeave={() => setHover(null)}
                    onFocus={() => setHover(d.id)}
                    onBlur={() => setHover(null)}
                    className="cursor-pointer outline-none"
                  >
                    <circle cx={x} cy={y} r={r + 10} fill="transparent" />
                    <circle cx={x} cy={y} r={r} fill={col} stroke="var(--raised)" strokeWidth={2.5} style={{ transformOrigin: `${x}px ${y}px`, transform: hover === d.id ? "scale(1.15)" : undefined, transition: "transform 250ms cubic-bezier(.22,1,.36,1)", animation: `pop 600ms ${250 + delay}ms cubic-bezier(.22,1,.36,1) both` }} />
                  </Link>
                );
              })()}
            </g>
          );
        })}
        <circle cx={C} cy={C} r={24} fill="var(--raised)" stroke="var(--border-strong)" />
        <circle cx={C} cy={C} r={7} fill="var(--accent)" />
      </svg>
      </div>
      {/* Caption sits below the chart so it never covers the outer ring of topics. */}
      <div aria-live="polite" className="pointer-events-none mt-4 flex justify-center">
        <div className="glass-strong rounded-full px-4 py-2 text-center text-[13px] transition-all duration-300">
          {active ? (
            <>
              <span className="font-medium text-fg">{active.name}</span>
              <span className="ml-2 text-muted">
                {active.topics} topics, {fmt.int(active.statements)} statements
              </span>
            </>
          ) : (
            <span className="text-muted">
              {domains.length} domains, {domains.reduce((a, d) => a + d.groups.length, 0)} groups, {domains.reduce((a, d) => a + d.topics, 0)} topics from {fmt.int(total)} skill statements
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

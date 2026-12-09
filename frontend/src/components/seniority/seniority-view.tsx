"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import type { SeniorityFile } from "@/schemas/snapshot";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { Tip } from "@/components/ui/tooltip";
import { InfoTip } from "@/components/common/page";
import { cn, fmt } from "@/lib/utils";

export function ModelComparison({ s }: { s: SeniorityFile }) {
  const groups = [
    { title: "Three bands (Junior / Mid / Senior)", rows: s.summary.filter((r) => r.model.includes("3 bands")) },
    { title: "Junior vs Senior", rows: s.summary.filter((r) => r.model.includes("Junior vs Senior")) },
  ];
  return (
    <Card>
      <CardHeader title="How well do skills predict seniority?" description="Cross-validated accuracy of each model against the posting's stated level" actions={<InfoTip>Bands map stated levels: Junior = Internship, Entry level · Mid = Associate, Mid-Senior · Senior = Director, Executive. Postings with no stated level are excluded.</InfoTip>} />
      <CardBody className="space-y-5">
        {groups.map((g) => {
          const base = g.rows.find((r) => r.model.startsWith("Majority"));
          return (
            <div key={g.title}>
              <div className="mb-2 flex items-baseline justify-between text-xs">
                <span className="font-medium text-fg-2">{g.title}</span>
                <span className="num text-faint">n = {g.rows[0]?.postings}</span>
              </div>
              <ul className="space-y-1.5">
                {[...g.rows].sort((a, b) => b.accuracy - a.accuracy).map((r) => {
                  const skillsOnly = r.model.startsWith("Skills only");
                  return (
                    <li key={r.model} className="grid grid-cols-[200px_1fr_52px_64px] items-center gap-3 text-xs">
                      <span className={cn("truncate", skillsOnly ? "font-medium text-fg" : "text-fg-2")}>{r.model.replace(/ \((3 bands|Junior vs Senior)\)/, "")}</span>
                      <span className="relative h-2 rounded-sm bg-surface-3">
                        <span className="absolute inset-y-0 left-0 rounded-sm" style={{ width: `${r.accuracy * 100}%`, background: skillsOnly ? "var(--skill)" : "var(--border-strong)" }} />
                        {base && <span className="absolute -top-1 -bottom-1 w-px bg-partial" style={{ left: `${base.accuracy * 100}%` }} />}
                      </span>
                      <span className="num text-right text-fg">{fmt.pct(r.accuracy)}</span>
                      <span className="num text-right text-faint" title="Macro F1">{r.macro_f1 == null ? "F1 —" : `F1 ${fmt.score(r.macro_f1, 2)}`}</span>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
        <p className="flex items-center gap-1.5 text-2xs text-faint"><span className="inline-block h-3 w-px bg-partial" /> majority-class baseline (where computed). Title keywords outperform skills on three bands; skills separate Junior from Senior well.</p>
      </CardBody>
    </Card>
  );
}

export function Confusion({ s }: { s: SeniorityFile }) {
  const labels = ["Junior", "Mid", "Senior"];
  const rows = labels.map((t) => s.confusion.find((r) => String(r.index) === `true ${t}`) ?? {});
  const vals = rows.flatMap((r) => labels.map((p) => Number((r as Record<string, unknown>)[`pred ${p}`] ?? 0)));
  const max = Math.max(...vals, 1);
  return (
    <Card>
      <CardHeader title="Confusion matrix" description="Skills-only model, three bands (rows: stated · columns: predicted)" />
      <CardBody>
        <table className="w-full border-separate border-spacing-1 text-xs">
          <thead>
            <tr><th /><th colSpan={3} className="pb-1 text-2xs font-semibold text-faint">Predicted</th></tr>
            <tr><th />{labels.map((l) => <th key={l} className="text-2xs font-medium text-muted">{l}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r, i) => {
              const tot = labels.reduce((a, p) => a + Number((r as Record<string, unknown>)[`pred ${p}`] ?? 0), 0);
              return (
                <tr key={labels[i]}>
                  <th scope="row" className="pr-2 text-right text-2xs font-medium text-muted">{labels[i]}</th>
                  {labels.map((p, j) => {
                    const v = Number((r as Record<string, unknown>)[`pred ${p}`] ?? 0);
                    return (
                      <td key={p} className={cn("h-14 rounded-md text-center", i === j && "ring-1 ring-accent/50")} style={{ background: `color-mix(in oklab, var(--accent) ${Math.round((v / max) * 34)}%, var(--raised))` }}>
                        <div className="num text-sm text-fg">{v}</div>
                        <div className="num text-2xs text-fg">{fmt.pct0(v / tot)}</div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </CardBody>
    </Card>
  );
}

export function Signals({ s }: { s: SeniorityFile }) {
  const [side, setSide] = useState<"senior" | "junior">("senior");
  const rows = useMemo(() => [...s.signals].filter((r) => r.postings >= 10).sort((a, b) => (side === "senior" ? b.lift_senior - a.lift_senior : b.lift_junior - a.lift_junior)).slice(0, 12), [s.signals, side]);
  const max = Math.max(...rows.map((r) => Math.max(r.lift_senior, r.lift_junior)), 1);
  return (
    <Card>
      <CardHeader
        title="Seniority signals"
        description="Skill topics over-represented at one end, as lift vs. all banded postings (topics in ≥ 10 postings)"
        actions={<Select value={side} onChange={(e) => setSide(e.target.value as typeof side)} aria-label="Signal direction" className="w-auto"><option value="senior">Senior-leaning</option><option value="junior">Junior-leaning</option></Select>}
      />
      <CardBody>
        <ul className="space-y-1.5">
          {rows.map((r) => (
            <li key={r.skill_id}>
              <Tip content={<><div className="font-medium text-fg">{r.skill}</div><div className="num">junior {fmt.lift(r.lift_junior)} · mid {fmt.lift(r.lift_mid)} · senior {fmt.lift(r.lift_senior)}</div><div>{r.postings} postings</div></>}>
                <Link href={`/taxonomy/skills/${r.skill_id}`} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_52px] items-center gap-3 rounded px-1 py-0.5 text-xs hover:bg-surface-2">
                  <span className="min-w-0"><span className="block truncate text-fg-2">{r.skill}</span><span className="block truncate text-2xs text-faint">{r.group}</span></span>
                  <span className="relative h-2 rounded-sm bg-surface-3">
                    <span className="absolute inset-y-0 left-0 rounded-sm" style={{ width: `${((side === "senior" ? r.lift_senior : r.lift_junior) / max) * 100}%`, background: side === "senior" ? "var(--d2)" : "var(--d1)" }} />
                    <span className="absolute -top-1 -bottom-1 w-px bg-fg-2" style={{ left: `${(1 / max) * 100}%` }} />
                  </span>
                  <span className="num text-right text-fg">{fmt.lift(side === "senior" ? r.lift_senior : r.lift_junior)}</span>
                </Link>
              </Tip>
            </li>
          ))}
        </ul>
        <p className="mt-3 flex items-center gap-1.5 text-2xs text-faint"><span className="inline-block h-3 w-px bg-fg-2" /> lift = 1 (no difference). Association, not causation.</p>
      </CardBody>
    </Card>
  );
}

export function Mobility({ s }: { s: SeniorityFile }) {
  const families = useMemo(() => [...new Set(s.mobility.map((m) => m.job_family))].sort(), [s.mobility]);
  const [fam, setFam] = useState(families[0] ?? "");
  const rows = useMemo(() => s.mobility.filter((m) => m.job_family === fam).sort((a, b) => b.gap - a.gap).slice(0, 12), [s.mobility, fam]);
  const r0 = rows[0];
  return (
    <Card>
      <CardHeader
        title="Junior → senior skill gaps"
        description="Within a job family: share of junior postings vs. senior postings that ask for each skill topic"
        actions={<Select value={fam} onChange={(e) => setFam(e.target.value)} aria-label="Job family" className="w-auto max-w-[240px]">{families.map((f) => <option key={f}>{f}</option>)}</Select>}
      />
      <CardBody>
        {r0 && <div className="mb-3 text-xs text-muted">Comparing <span className="num text-fg">{r0.junior_postings}</span> junior and <span className="num text-fg">{r0.senior_postings}</span> senior postings. Small groups: treat as directional.</div>}
        <div className="mb-1 grid grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_52px] gap-3 text-2xs font-semibold text-faint"><span>Skill</span><span className="flex justify-between"><span>0%</span><span>100%</span></span><span className="text-right">Gap</span></div>
        <ul className="space-y-1">
          {rows.map((r) => (
            <li key={r.skill_id}>
              <Tip content={<><div className="font-medium text-fg">{r.skill}</div><div className="num">junior {r.junior_with_skill}/{r.junior_postings} ({fmt.pct0(r.share_junior)}) → senior {r.senior_with_skill}/{r.senior_postings} ({fmt.pct0(r.share_senior)})</div></>}>
                <Link href={`/taxonomy/skills/${r.skill_id}`} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_52px] items-center gap-3 rounded px-1 py-1 text-xs hover:bg-surface-2">
                  <span className="truncate text-fg-2">{r.skill}</span>
                  <span className="relative h-4">
                    <span className="absolute top-1/2 h-px w-full bg-border" />
                    <span className="absolute top-1/2 h-[2px] -translate-y-1/2 bg-fg-2/60" style={{ left: `${Math.min(r.share_junior, r.share_senior) * 100}%`, width: `${Math.abs(r.share_senior - r.share_junior) * 100}%` }} />
                    <span className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface" style={{ left: `${r.share_junior * 100}%`, background: "var(--d1)" }} />
                    <span className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface" style={{ left: `${r.share_senior * 100}%`, background: "var(--d2)" }} />
                  </span>
                  <span className="num text-right text-fg">{r.gap > 0 ? "+" : ""}{fmt.pct0(r.gap)}</span>
                </Link>
              </Tip>
            </li>
          ))}
        </ul>
        <div className="mt-3 flex items-center gap-4 text-2xs text-faint">
          <span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: "var(--d1)" }} /> junior postings</span>
          <span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: "var(--d2)" }} /> senior postings</span>
        </div>
      </CardBody>
    </Card>
  );
}

export function ByFamily({ s }: { s: SeniorityFile }) {
  const rows = [...s.byFamily].sort((a, b) => b.accuracy - a.accuracy);
  return (
    <Card>
      <CardHeader title="Junior vs senior accuracy by family" description="Skills-only model; postings per family in the comparison shown" />
      <CardBody>
        <ul className="space-y-1.5">
          {rows.map((r) => (
            <li key={r.job_family} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_44px_32px] items-center gap-3 text-xs">
              <span className="truncate text-fg-2">{r.job_family}</span>
              <span className="h-2 rounded-sm bg-surface-3"><span className="block h-full rounded-sm bg-skill/80" style={{ width: `${r.accuracy * 100}%` }} /></span>
              <span className="num text-right text-fg">{fmt.pct0(r.accuracy)}</span>
              <span className="num text-right text-faint">{r.junior_senior_postings}</span>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  );
}

"use client";
import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import type { WorkforceFile } from "@/schemas/snapshot";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { Tip } from "@/components/ui/tooltip";
import { EChart, base, type ChartTheme } from "@/components/charts/echart";
import { InfoTip } from "@/components/common/page";
import { domainColor } from "@/lib/colors";
import { fmt } from "@/lib/utils";

type Meta = Record<string, { name: string; group: string; domainId: string }>;

export function WorkforceView({ w, skills, tasks }: { w: WorkforceFile; skills: Meta; tasks: Meta }) {
  const [family, setFamily] = useState(() => [...w.families].sort((a, b) => b.postings - a.postings)[0]!.name);
  const [side, setSide] = useState<"skill" | "task">("skill");
  const [rank, setRank] = useState<"share" | "lift">("share");
  const total = w.families.reduce((a, f) => a + f.postings, 0);
  const fi = w.families.findIndex((f) => f.name === family);
  const fam = w.families[fi]!;

  const profile = useMemo(() => {
    const ids = side === "skill" ? w.skillIds.map(String) : w.taskIds;
    const m = side === "skill" ? w.skillPostingsByFamily : w.taskPostingsByFamily;
    const meta = side === "skill" ? skills : tasks;
    return ids
      .map((id, j) => {
        const n = m[fi]?.[j] ?? 0;
        const overall = m.reduce((a, row) => a + (row[j] ?? 0), 0);
        const share = n / fam.postings;
        const overallShare = overall / total;
        return { id, name: meta[id]?.name ?? id, group: meta[id]?.group ?? "", domainId: meta[id]?.domainId ?? "", n, share, lift: overallShare > 0 ? share / overallShare : null, overall };
      })
      .filter((r) => r.n > 0 && (rank === "share" || r.n >= 3))
      .sort((a, b) => (rank === "share" ? b.share - a.share : (b.lift ?? 0) - (a.lift ?? 0)))
      .slice(0, 15);
  }, [side, w, skills, tasks, fi, fam.postings, total, rank]);

  const maxFam = Math.max(...w.families.map((f) => f.postings));

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
        <Card>
          <CardHeader title="Job families" description="Select a family to see what it asks for." />
          <ul className="px-2 pb-3">
            {[...w.families].sort((a, b) => b.postings - a.postings).map((f) => (
              <li key={f.name}>
                <button type="button" onClick={() => setFamily(f.name)} aria-pressed={f.name === family} className={`grid w-full grid-cols-[1fr_90px_28px] items-center gap-2 rounded-xl px-3 py-2 text-left text-[13px] transition-colors ${f.name === family ? "bg-accent/12 text-fg" : "hover:bg-surface-3"}`}>
                  <span className={`truncate ${f.name === family ? "text-fg" : "text-fg-2"}`}>{f.name}</span>
                  <span className="h-1.5 rounded-full bg-surface-3"><span className="block h-full rounded-full bg-accent/80" style={{ width: `${(f.postings / maxFam) * 100}%` }} /></span>
                  <span className="num text-right text-muted">{f.postings}</span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <CardHeader
            title={family}
            description={`${fam.postings} postings · ${fmt.int(fam.skillMentions)} skill mentions · ${fmt.int(fam.taskStatements)} duty statements`}
            actions={
              <>
                <Segmented label="Side" value={side} onChange={setSide} options={[{ value: "skill", label: "Skills" }, { value: "task", label: "Tasks" }]} />
                <Segmented label="Rank by" value={rank} onChange={setRank} options={[{ value: "share", label: "Most common", title: "Share of this family's postings" }, { value: "lift", label: "Most distinctive", title: "Share in family ÷ share across all postings (topics in ≥ 3 family postings)" }]} />
              </>
            }
          />
          <CardBody>
            <div className="mb-2 grid grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_64px_56px] gap-3 text-xs font-medium text-faint">
              <span>{side === "skill" ? "Skill topic" : "Task topic"}</span>
              <span>Share of family postings</span>
              <span className="text-right">Postings</span>
              <span className="text-right">Lift</span>
            </div>
            <ul className="space-y-1">
              {profile.map((r) => (
                <li key={r.id}>
                  <Tip content={<><div className="font-medium text-fg">{r.name}</div><div>{r.group}</div><div className="num mt-1">{r.n} of {fam.postings} postings ({fmt.pct(r.share)}) · overall {r.overall} of {total} ({fmt.pct(r.overall / total)})</div></>}>
                    <Link href={`/taxonomy/${side === "skill" ? "skills" : "tasks"}/${r.id}`} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_64px_56px] items-center gap-3 rounded-xl px-2 py-1.5 text-[13px] hover:bg-surface-3">
                      <span className="flex min-w-0 items-center gap-1.5"><span className="size-2 shrink-0 rounded-[2px]" style={{ background: domainColor(r.domainId) }} /><span className="truncate text-fg-2">{r.name}</span></span>
                      <span className="relative h-2 rounded-full bg-surface-3">
                        <span className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${r.share * 100}%`, background: side === "skill" ? "var(--skill)" : "var(--task)" }} />
                        <span className="absolute -top-0.5 -bottom-0.5 w-px bg-fg-2" style={{ left: `${(r.overall / total) * 100}%` }} title="Share across all postings" />
                      </span>
                      <span className="num text-right text-muted">{r.n}</span>
                      <span className="num text-right text-fg-2">{fmt.lift(r.lift)}</span>
                    </Link>
                  </Tip>
                </li>
              ))}
            </ul>
            <p className="mt-3 flex items-center gap-1.5 text-2xs text-faint">
              <span className="inline-block h-2.5 w-px bg-fg-2" /> tick = share across all 400 postings. Lift &gt; 1 means the topic is more common in this family than overall. Small families make lifts noisy.
            </p>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

export function FamilyHeatmap({ w, skills }: { w: WorkforceFile; skills: Meta }) {
  const [n, setN] = useState("30");
  const option = useCallback(
    ({ hex, mode }: ChartTheme) => {
      const fams = [...w.families].sort((a, b) => b.postings - a.postings);
      const totals = w.skillIds.map((_, j) => w.skillPostingsByFamily.reduce((a, r) => a + (r[j] ?? 0), 0));
      const top = w.skillIds.map((id, j) => ({ id, j, t: totals[j]! })).sort((a, b) => b.t - a.t).slice(0, Number(n));
      const data: [number, number, number][] = [];
      fams.forEach((f, y) => {
        const fi = w.families.indexOf(f);
        top.forEach((s, x) => data.push([x, y, (w.skillPostingsByFamily[fi]?.[s.j] ?? 0) / f.postings]));
      });
      const seq = mode === "dark" ? ["#151a29", "#22305a", "#3b4fa8", "#7a83f0", "#d4d7ff"] : ["#f4f5fb", "#d3d6f6", "#9aa1ec", "#5b5fd8", "#2c2a8f"];
      return {
        ...base(hex),
        grid: { left: 190, right: 16, top: 8, bottom: 150 },
        tooltip: { ...base(hex).tooltip, formatter: (p: { value: [number, number, number] }) => `<b>${fams[p.value[1]]!.name}</b><br/>${skills[String(top[p.value[0]]!.id)]?.name}<br/>${(p.value[2] * 100).toFixed(0)}% of the family's postings` },
        xAxis: { type: "category", data: top.map((s) => skills[String(s.id)]?.name ?? s.id), axisLabel: { color: hex.muted, fontSize: 10, rotate: 50, interval: 0, width: 150, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
        yAxis: { type: "category", data: fams.map((f) => `${f.name} (${f.postings})`), inverse: true, axisLabel: { color: hex.text2, fontSize: 11, width: 180, overflow: "truncate" }, axisTick: { show: false }, axisLine: { show: false } },
        visualMap: { min: 0, max: 1, show: false, inRange: { color: seq } },
        series: [{ type: "heatmap", data, itemStyle: { borderColor: hex.surface, borderWidth: 1 }, emphasis: { itemStyle: { borderColor: hex.text, borderWidth: 1 } } }],
      };
    },
    [w, skills, n],
  );
  return (
    <Card>
      <CardHeader
        title="Skill demand across families"
        description="Share of each family's postings that contain the skill topic, for the most widespread skill topics"
        actions={
          <>
            <InfoTip>Cell = postings in the family with at least one statement in the topic ÷ the family&apos;s postings. Rows sorted by family size (postings in brackets).</InfoTip>
            <Select value={n} onChange={(e) => setN(e.target.value)} aria-label="Number of topics" className="w-auto">
              {["20", "30", "45"].map((x) => <option key={x} value={x}>Top {x} topics</option>)}
            </Select>
          </>
        }
      />
      <div className="p-2">
        <EChart option={option} height={620} ariaLabel="Heatmap: share of postings in each job family that mention each of the most common skill topics" />
        <div className="flex items-center justify-end gap-2 px-3 pb-1 text-2xs text-faint">
          0% <span className="h-2 w-28 rounded-sm" style={{ background: "linear-gradient(90deg,var(--surface-3),var(--skill))" }} /> 100% of family postings
        </div>
      </div>
    </Card>
  );
}

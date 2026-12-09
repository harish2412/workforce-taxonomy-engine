"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import * as Popover from "@radix-ui/react-popover";
import { Download, Grid3x3, Network, Rows3, SlidersHorizontal, Waves, X } from "lucide-react";
import type { RelationshipsFile } from "@/schemas/snapshot";
import { REL_METRICS, RelIndex, type Pair, type RelMetric } from "@/lib/relationships";
import type { EntityMeta } from "./types";
import { PairInspector } from "./pair-inspector";
import { LayeredGraph, type GEdge, type GNode } from "@/components/graph/layered-graph";
import { EChart, base, type ChartTheme } from "@/components/charts/echart";
import { DataTable } from "@/components/common/data-table";
import { EmptyState } from "@/components/common/states";
import { InfoTip } from "@/components/common/page";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select, SearchInput } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Sheet } from "@/components/ui/dialog";
import { domainColor, domainHex } from "@/lib/colors";
import { normalize } from "@/lib/search";
import { download, toCSV } from "@/lib/export";
import { fmt } from "@/lib/utils";

type View = "graph" | "sankey" | "heatmap" | "pairs";

export function RelationshipExplorer({ rel: raw, tasks, skills }: { rel: RelationshipsFile; tasks: EntityMeta[]; skills: EntityMeta[] }) {
  const rel = useMemo(() => new RelIndex(raw), [raw]);
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const tById = useMemo(() => new Map(tasks.map((t) => [t.id, t])), [tasks]);
  const sById = useMemo(() => new Map(skills.map((s) => [s.id, s])), [skills]);
  const taskDomains = useMemo(() => [...new Map(tasks.map((t) => [t.domainId, t.domain])).entries()], [tasks]);

  const view = (sp.get("view") as View) || "graph";
  const metric = (sp.get("metric") as RelMetric) || "affinity";
  const focusTask = sp.get("task");
  const focusSkill = sp.get("skill");
  const rawDomain = sp.get("domain");
  const domain = rawDomain === "all" ? "" : (rawDomain ?? (focusTask || focusSkill ? "" : (taskDomains[0]?.[0] ?? "")));
  const k = Number(sp.get("k") ?? 3);
  const pairKey = sp.get("pair");

  const set = useCallback(
    (patch: Record<string, string | null>) => {
      const n = new URLSearchParams(sp.toString());
      for (const [key, v] of Object.entries(patch)) {
        if (v) n.set(key, v);
        else n.delete(key);
      }
      router.replace(`${pathname}?${n.toString()}`, { scroll: false });
    },
    [sp, router, pathname],
  );

  const pair = useMemo(() => {
    if (!pairKey) return null;
    const [t, s] = pairKey.split("~");
    return t && s ? rel.pair(t, Number(s)) : null;
  }, [pairKey, rel]);
  const selectPair = (p: Pair) => set({ pair: `${p.taskId}~${p.skillId}` });

  // ------- graph model
  const graph = useMemo(() => {
    const nodes = new Map<string, GNode>();
    const edges: GEdge[] = [];
    let pairs: Pair[] = [];
    if (focusTask) pairs = rel.topSkillsForTask(focusTask, Math.max(k * 3, 8), metric);
    else if (focusSkill) pairs = rel.topTasksForSkill(Number(focusSkill), Math.max(k * 3, 8), metric);
    else pairs = rel.strongest({ perTask: k, metric, tasks: new Set(tasks.filter((t) => !domain || t.domainId === domain).map((t) => t.id)) });
    const [lo, hi] = rel.range(metric);
    for (const p of pairs) {
      const t = tById.get(p.taskId)!;
      const s = sById.get(String(p.skillId))!;
      nodes.set(`t:${t.id}`, { id: `t:${t.id}`, label: t.name, kind: "task", layer: 0, sub: t.group, color: domainColor(t.domainId), badge: t.id });
      nodes.set(`s:${s.id}`, { id: `s:${s.id}`, label: s.name, kind: "skill", layer: 1, sub: s.group, color: domainColor(s.domainId), badge: `#${s.id}` });
      edges.push({
        id: `${p.taskId}~${p.skillId}`,
        source: `t:${t.id}`,
        target: `s:${s.id}`,
        weight: hi > lo ? (p[metric] - lo) / (hi - lo) : 0.5,
        label: metric === "shared" ? String(p.shared) : fmt.score(p[metric]),
      });
    }
    return { nodes: [...nodes.values()], edges, pairs };
  }, [focusTask, focusSkill, domain, k, metric, rel, tasks, tById, sById]);

  const focusLabel = focusTask ? tById.get(focusTask)?.name : focusSkill ? sById.get(focusSkill)?.name : null;

  const caption =
    view === "graph"
      ? focusLabel
        ? `Strongest links for ${focusLabel}. Select a node to refocus or an edge to inspect the pair.`
        : `${graph.nodes.filter((n) => n.kind === "task").length} tasks with their top ${k} skills. Select a node to focus it or an edge to inspect the pair; edge weight encodes ${REL_METRICS[metric].label.toLowerCase()}.`
      : view === "sankey"
        ? `Each task contributes its top ${k} skills by ${REL_METRICS[metric].short.toLowerCase()}; band width counts those links between task groups and skill groups.`
        : view === "heatmap"
          ? `${raw.taskIds.length} tasks × ${raw.skillIds.length} skills, ordered by domain and group. Select a cell to inspect the pair.`
          : `${fmt.int(raw.taskIds.length * raw.skillIds.length)} pairs. Select a row to inspect it.`;

  return (
    <div>
      <Tabs value={view} onValueChange={(v) => set({ view: v === "graph" ? null : v })}>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <TabsList>
            <TabsTrigger value="graph"><Network /> Graph</TabsTrigger>
            <TabsTrigger value="sankey"><Waves /> Flows</TabsTrigger>
            <TabsTrigger value="heatmap"><Grid3x3 /> Heatmap</TabsTrigger>
            <TabsTrigger value="pairs"><Rows3 /> Table</TabsTrigger>
          </TabsList>
          <div className="ml-auto flex flex-wrap items-center gap-2">
            {(focusTask || focusSkill) && (
              <span className="glass inline-flex h-9 max-w-[320px] items-center gap-2 rounded-full pr-1 pl-3.5 text-[13px] text-fg-2">
                <span className="truncate">Focus: <span className="text-fg">{focusLabel}</span></span>
                <button onClick={() => set({ task: null, skill: null })} aria-label="Clear focus" className="flex size-7 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg"><X className="size-3.5" /></button>
              </span>
            )}
            {!focusTask && !focusSkill && (view === "graph" || view === "sankey") && (
              <Select aria-label="Task domain" value={domain || "all"} onChange={(e) => set({ domain: e.target.value })} className="w-auto max-w-[260px]">
                {taskDomains.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
                <option value="all">All task domains</option>
              </Select>
            )}
            <Popover.Root>
              <Popover.Trigger asChild>
                <Button variant="secondary"><SlidersHorizontal /> Options</Button>
              </Popover.Trigger>
              <Popover.Portal>
                <Popover.Content align="end" sideOffset={8} className="glass-raised z-50 w-[340px] space-y-4 rounded-[20px] p-4">
                  <div>
                    <div className="mb-2 flex items-center gap-1.5 text-[13px] font-medium text-fg">Link strength <InfoTip>{REL_METRICS[metric].explain}</InfoTip></div>
                    <Segmented<RelMetric>
                      label="Metric"
                      value={metric}
                      onChange={(m) => set({ metric: m === "affinity" ? null : m })}
                      className="w-full [&>button]:flex-1"
                      options={(Object.keys(REL_METRICS) as RelMetric[]).map((m) => ({ value: m, label: REL_METRICS[m].short, title: REL_METRICS[m].explain }))}
                    />
                  </div>
                  <label className="block">
                    <span className="mb-2 block text-[13px] font-medium text-fg">Links per task</span>
                    <Select aria-label="Links per task" value={String(k)} onChange={(e) => set({ k: e.target.value === "3" ? null : e.target.value })}>
                      {[1, 2, 3, 5].map((n) => <option key={n} value={n}>Top {n}</option>)}
                    </Select>
                  </label>
                  <label className="block">
                    <span className="mb-2 block text-[13px] font-medium text-fg">Focus on a task</span>
                    <Select aria-label="Focus task" value={focusTask ?? ""} onChange={(e) => set({ task: e.target.value || null, skill: null, domain: null })}>
                      <option value="">Any task</option>
                      {tasks.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                    </Select>
                  </label>
                  <label className="block">
                    <span className="mb-2 block text-[13px] font-medium text-fg">Focus on a skill</span>
                    <Select aria-label="Focus skill" value={focusSkill ?? ""} onChange={(e) => set({ skill: e.target.value || null, task: null, domain: null })}>
                      <option value="">Any skill</option>
                      {[...skills].sort((a, b) => a.name.localeCompare(b.name)).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </Select>
                  </label>
                </Popover.Content>
              </Popover.Portal>
            </Popover.Root>
          </div>
        </div>

        <TabsContent value="graph">
          <Card className="overflow-hidden">
            {graph.nodes.length ? (
              <LayeredGraph
                nodes={graph.nodes}
                edges={graph.edges}
                height="max(480px, calc(100dvh - 20rem))"
                layerGap={320}
                selected={focusTask ? `t:${focusTask}` : focusSkill ? `s:${focusSkill}` : null}
                selectedEdge={pairKey}
                onSelectEdge={(id) => {
                  const p = graph.pairs.find((x) => `${x.taskId}~${x.skillId}` === id);
                  if (p) selectPair(p);
                }}
                onSelectNode={(id) => {
                  if (!id) return;
                  if (id.startsWith("t:")) set({ task: id.slice(2), skill: null, domain: null });
                  else set({ skill: id.slice(2), task: null, domain: null });
                }}
              />
            ) : (
              <EmptyState title="Nothing to draw">No pairs for this selection.</EmptyState>
            )}
          </Card>
        </TabsContent>
        <TabsContent value="sankey">
          <Card className="p-4">
            <Sankey rel={rel} tasks={tasks} skills={skills} k={k} metric={metric} domain={focusTask || focusSkill ? "" : domain} />
          </Card>
        </TabsContent>
        <TabsContent value="heatmap">
          <Card className="p-3">
            <Heatmap rel={rel} tasks={tasks} skills={skills} metric={metric} onSelect={selectPair} />
          </Card>
        </TabsContent>
        <TabsContent value="pairs">
          <Card className="overflow-hidden">
            <PairsTable rel={rel} tById={tById} sById={sById} metric={metric} focusTask={focusTask} focusSkill={focusSkill} onSelect={selectPair} selected={pairKey} />
          </Card>
        </TabsContent>
        <p className="mt-3 text-xs text-faint">{caption}</p>
      </Tabs>
      <Sheet open={!!pair} onOpenChange={(v) => !v && set({ pair: null })} title="Task–skill pair">
        {pair && <PairInspector pair={pair} rel={rel} task={tById.get(pair.taskId)!} skill={sById.get(String(pair.skillId))!} />}
      </Sheet>
    </div>
  );
}

function orderBy<T extends EntityMeta>(xs: T[]) {
  return [...xs].sort((a, b) => a.domainId.localeCompare(b.domainId, undefined, { numeric: true }) || a.groupId.localeCompare(b.groupId, undefined, { numeric: true }) || a.name.localeCompare(b.name));
}

function Heatmap({ rel, tasks, skills, metric, onSelect }: { rel: RelIndex; tasks: EntityMeta[]; skills: EntityMeta[]; metric: RelMetric; onSelect: (p: Pair) => void }) {
  const ts = useMemo(() => orderBy(tasks), [tasks]);
  const ss = useMemo(() => orderBy(skills), [skills]);
  const option = useCallback(
    ({ hex, mode }: ChartTheme) => {
      const data: [number, number, number][] = [];
      ts.forEach((t, y) =>
        ss.forEach((s, x) => {
          const i = rel.ti.get(t.id)!;
          const j = rel.sj.get(Number(s.id))!;
          data.push([x, y, rel.value(i, j, metric)]);
        }),
      );
      const [lo, hi] = rel.range(metric);
      const seq = mode === "dark" ? ["#151a29", "#1d3a6b", "#2a63b8", "#5b9cf0", "#bcdcff"] : ["#f3f6fb", "#c9dcf6", "#7fb0ec", "#2f78d6", "#0f3f8c"];
      return {
        ...base(hex),
        grid: { left: 8, right: 70, top: 10, bottom: 10, containLabel: false },
        tooltip: {
          ...base(hex).tooltip,
          formatter: (p: { value: [number, number, number] }) => {
            const t = ts[p.value[1]]!;
            const s = ss[p.value[0]]!;
            return `<div style="font-size:11px;opacity:.7">${t.id}</div><div style="font-weight:600;color:${hex.task}">${t.name}</div><div style="font-weight:600;color:${hex.skill}">${s.name}</div><div style="margin-top:4px">${REL_METRICS[metric].short}: <b>${metric === "shared" ? p.value[2] : p.value[2].toFixed(3)}</b></div>`;
          },
        },
        xAxis: { type: "category", data: ss.map((s) => s.name), show: false },
        yAxis: { type: "category", data: ts.map((t) => t.name), show: false, inverse: true },
        visualMap: {
          min: lo,
          max: hi,
          orient: "vertical",
          right: 4,
          top: "middle",
          itemHeight: 220,
          itemWidth: 10,
          calculable: false,
          inRange: { color: seq },
          textStyle: { color: hex.muted, fontSize: 10 },
          formatter: (v: number) => (metric === "shared" ? String(Math.round(v)) : v.toFixed(2)),
        },
        series: [{ type: "heatmap", data, progressive: 0, emphasis: { itemStyle: { borderColor: hex.text, borderWidth: 1 } } }],
      };
    },
    [ts, ss, rel, metric],
  );
  return (
    <div>
      <div className="flex">
        <div className="w-3 shrink-0">
          {groupBands(ts).map((b) => <div key={b.id} title={b.name} style={{ height: `${(b.n / ts.length) * 100}%`, background: domainColor(b.id) }} className="w-1.5 rounded-sm opacity-80" />)}
        </div>
        <div className="flex-1">
          <EChart
            option={option}
            height={620}
            ariaLabel={`Heatmap of ${REL_METRICS[metric].label} for ${ts.length} task topics (rows) by ${ss.length} skill topics (columns)`}
            onEvents={{
              click: (p) => {
                const v = (p as { value?: [number, number, number] }).value;
                if (!v) return;
                const pr = rel.pair(ts[v[1]]!.id, Number(ss[v[0]]!.id));
                if (pr) onSelect(pr);
              },
            }}
          />
        </div>
      </div>
      <div className="mt-1 ml-3 flex h-1.5 pr-[70px]">
        {groupBands(ss).map((b) => <div key={b.id} title={b.name} style={{ width: `${(b.n / ss.length) * 100}%`, background: domainColor(b.id) }} className="h-1.5 rounded-sm opacity-80" />)}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 px-3 text-2xs text-faint">
        <span>Rows: task topics · columns: skill topics, both grouped by domain (colour bands). Single-hue scale: darker/brighter = stronger.</span>
      </div>
    </div>
  );
}
function groupBands(xs: EntityMeta[]) {
  const out: { id: string; name: string; n: number }[] = [];
  for (const x of xs) {
    const last = out[out.length - 1];
    if (last && last.id === x.domainId) last.n++;
    else out.push({ id: x.domainId, name: x.domain, n: 1 });
  }
  return out;
}

function Sankey({ rel, tasks, skills, k, metric, domain }: { rel: RelIndex; tasks: EntityMeta[]; skills: EntityMeta[]; k: number; metric: RelMetric; domain: string }) {
  const option = useCallback(
    ({ hex, mode }: ChartTheme) => {
      const tMeta = new Map(tasks.map((t) => [t.id, t]));
      const sMeta = new Map(skills.map((s) => [s.id, s]));
      const pairs = rel.strongest({ perTask: k, metric, tasks: new Set(tasks.filter((t) => !domain || t.domainId === domain).map((t) => t.id)) });
      const links = new Map<string, number>();
      const nodes = new Map<string, { name: string; itemStyle: { color: string }; depth: number }>();
      for (const p of pairs) {
        const t = tMeta.get(p.taskId)!;
        const s = sMeta.get(String(p.skillId))!;
        const a = `Task · ${t.group}`;
        const b = `Skill · ${s.group}`;
        // task side in the task colour: domain slots are shared by id across the two taxonomies
        nodes.set(a, { name: a, itemStyle: { color: hex.task }, depth: 0 });
        nodes.set(b, { name: b, itemStyle: { color: domainHex(s.domainId, mode) }, depth: 1 });
        links.set(`${a}|${b}`, (links.get(`${a}|${b}`) ?? 0) + 1);
      }
      return {
        ...base(hex),
        tooltip: { ...base(hex).tooltip, trigger: "item", formatter: (p: { dataType: string; data: { source?: string; target?: string; value?: number }; name: string; value: number }) => (p.dataType === "edge" ? `${p.data.source!.replace(/^Task · /, "")} → ${p.data.target!.replace(/^Skill · /, "")}<br/><b>${p.data.value}</b> top-${k} links` : `${p.name}<br/><b>${p.value}</b> links`) },
        series: [
          {
            type: "sankey",
            left: 8,
            right: 230,
            top: 8,
            bottom: 8,
            nodeGap: 6,
            nodeWidth: 10,
            draggable: false,
            emphasis: { focus: "adjacency" },
            data: [...nodes.values()],
            links: [...links.entries()].map(([kk, v]) => {
              const [source, target] = kk.split("|");
              return { source, target, value: v };
            }),
            lineStyle: { color: "gradient", opacity: 0.32, curveness: 0.5 },
            label: { color: hex.text2, fontSize: 11, position: "right", width: 220, overflow: "truncate", formatter: (p: { name: string }) => p.name.replace(/^(Task|Skill) · /, "") },
            itemStyle: { borderWidth: 0 },
          },
        ],
      };
    },
    [rel, tasks, skills, k, metric, domain],
  );
  return <EChart option={option} height={Math.max(520, 60 + tasks.length * 6)} ariaLabel="Sankey diagram of top task-to-skill links aggregated from task groups to skill groups" />;
}

function PairsTable({ rel, tById, sById, metric, focusTask, focusSkill, onSelect, selected }: { rel: RelIndex; tById: Map<string, EntityMeta>; sById: Map<string, EntityMeta>; metric: RelMetric; focusTask: string | null; focusSkill: string | null; onSelect: (p: Pair) => void; selected: string | null }) {
  const [q, setQ] = useState("");
  type Row = Pair & { task: string; skill: string; key: string };
  const all = useMemo(() => {
    const out: Row[] = [];
    rel.r.taskIds.forEach((t, i) =>
      rel.r.skillIds.forEach((s, j) => {
        if (focusTask && t !== focusTask) return;
        if (focusSkill && String(s) !== focusSkill) return;
        out.push({ ...rel.at(i, j), task: tById.get(t)?.name ?? t, skill: sById.get(String(s))?.name ?? String(s), key: `${t}~${s}` });
      }),
    );
    return out;
  }, [rel, tById, sById, focusTask, focusSkill]);
  const rows = useMemo(() => {
    const n = normalize(q);
    return n ? all.filter((r) => normalize(`${r.task} ${r.skill} ${r.taskId}`).includes(n)) : all;
  }, [all, q]);
  const columns = useMemo<ColumnDef<Row, unknown>[]>(
    () => [
      { accessorKey: "task", header: "Task", cell: (c) => <span className="line-clamp-1 text-task">{String(c.getValue())}</span> },
      { accessorKey: "skill", header: "Skill", cell: (c) => <span className="line-clamp-1 text-skill">{String(c.getValue())}</span> },
      { accessorKey: "semantic", header: "Semantic", meta: { align: "right", width: 96 }, cell: (c) => <span className="num">{fmt.score(c.getValue())}</span> },
      { accessorKey: "cooccurrence", header: "Co-occ.", meta: { align: "right", width: 90 }, cell: (c) => <span className="num">{fmt.score(c.getValue())}</span> },
      { accessorKey: "shared", header: "Shared", meta: { align: "right", width: 80 }, cell: (c) => <span className="num">{String(c.getValue())}</span> },
      { accessorKey: "affinity", header: "Affinity", meta: { align: "right", width: 96 }, cell: (c) => <span className="num text-fg">{fmt.score(c.getValue())}</span> },
      { accessorKey: "rank", header: "Rank", meta: { align: "right", width: 70 }, cell: (c) => <span className="num text-muted">{String(c.getValue())}</span> },
    ],
    [],
  );
  return (
    <div>
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        <SearchInput value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by task or skill…" className="w-72" aria-label="Filter pairs" />
        <span className="num ml-auto text-xs text-muted">{fmt.int(rows.length)} pairs</span>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label="Export CSV"
          onClick={() => download("task-skill-pairs.csv", toCSV(rows.map((r) => ({ task_id: r.taskId, task: r.task, skill_id: r.skillId, skill: r.skill, semantic: r.semantic, cooccurrence: r.cooccurrence, shared_postings: r.shared, affinity: r.affinity, rank_in_task: r.rank }))), "text/csv")}
        >
          <Download />
        </Button>
      </div>
      <DataTable
        key={metric}
        caption="Task–skill pairs"
        data={rows}
        columns={columns}
        getRowId={(r) => r.key}
        onRowClick={onSelect}
        selectedId={selected}
        height="calc(100dvh - 19rem)"
        initialSort={[{ id: metric, desc: true }]}
      />
    </div>
  );
}

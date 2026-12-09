"use client";
import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { Box, Square, X } from "lucide-react";
import { useSnapshot } from "@/lib/data/client";
import { decodeSkillStatements, decodeTaskStatements } from "@/lib/data/decode";
import { EChart, base, type ChartTheme } from "@/components/charts/echart";
import { Card } from "@/components/ui/card";
import { Tip } from "@/components/ui/tooltip";
import { Dot } from "@/components/ui/badge";
import { SearchInput } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { Skeleton } from "@/components/ui/misc";
import { ErrorState } from "@/components/common/states";
import { domainColor, domainHex } from "@/lib/colors";
import { normalize } from "@/lib/search";
import { fmt } from "@/lib/utils";
import { Info } from "lucide-react";

interface Pt {
  i: number;
  id: string;
  text: string;
  topic: string;
  topicName: string;
  group: string;
  domainId: string;
  domain: string;
  x: number;
  y: number;
  z: number;
  req: boolean;
  extra?: string;
}

export function SemanticExplorer() {
  const [side, setSide] = useState<"skill" | "task">("skill");
  const [dim, setDim] = useState<"2d" | "3d">("2d");
  const [q, setQ] = useState("");
  const [topic, setTopic] = useState("");
  const [sel, setSel] = useState<Pt | null>(null);

  const skills = useSnapshot("skills");
  const tasks = useSnapshot("tasks");
  const ps = useSnapshot("projectionSkills", side === "skill");
  const pt = useSnapshot("projectionTasks", side === "task");
  const ss = useSnapshot("skillStatements", side === "skill");
  const ts = useSnapshot("taskStatements", side === "task");
  const proj = side === "skill" ? ps : pt;
  const stm = side === "skill" ? ss : ts;

  const points = useMemo<Pt[] | null>(() => {
    if (!proj.data || !stm.data || !skills.data || !tasks.data) return null;
    const pos = new Map(proj.data.ids.map((id, k) => [id, k]));
    const out: Pt[] = [];
    if (side === "skill") {
      const meta = new Map(skills.data.topics.map((t) => [t.id, t]));
      for (const s of decodeSkillStatements(stm.data as never)) {
        const k = pos.get(s.id);
        if (k === undefined) continue;
        const t = meta.get(s.topic);
        const [x, y] = proj.data.d2[k]!;
        const z = proj.data.d3[k]!;
        out.push({ i: out.length, id: s.id, text: s.text, topic: String(s.topic), topicName: t?.name ?? "Unassigned (noise)", group: t?.group ?? "—", domainId: t?.domainId ?? "none", domain: t?.domain ?? "Unassigned", x, y, z: z[2], req: t?.isRequirement ?? false, extra: `${s.nPostings} postings · ${s.category}` });
      }
    } else {
      const meta = new Map(tasks.data.topics.map((t) => [t.id, t]));
      for (const s of decodeTaskStatements(stm.data as never)) {
        const k = pos.get(s.id);
        if (k === undefined) continue;
        const t = meta.get(s.taskId);
        const [x, y] = proj.data.d2[k]!;
        const z = proj.data.d3[k]!;
        out.push({ i: out.length, id: s.id, text: s.text, topic: s.taskId, topicName: t?.name ?? s.taskId, group: t?.group ?? "—", domainId: t?.domainId ?? "none", domain: t?.domain ?? "—", x, y, z: z[2], req: false, extra: `posting ${s.jobId}` });
      }
    }
    return out;
  }, [proj.data, stm.data, skills.data, tasks.data, side]);

  const d3 = useMemo(() => {
    if (!proj.data || !points) return null;
    const pos = new Map(proj.data.ids.map((id, k) => [id, k]));
    return points.map((p) => proj.data!.d3[pos.get(p.id)!]!);
  }, [proj.data, points]);

  const topics = useMemo(() => {
    if (!points) return [];
    const m = new Map<string, { name: string; n: number }>();
    for (const p of points) m.set(p.topic, { name: p.topicName, n: (m.get(p.topic)?.n ?? 0) + 1 });
    return [...m.entries()].sort((a, b) => a[1].name.localeCompare(b[1].name));
  }, [points]);

  const highlighted = useMemo(() => {
    if (!points) return null;
    const n = normalize(q);
    if (!n && !topic) return null;
    return new Set(points.filter((p) => (!topic || p.topic === topic) && (!n || normalize(p.text).includes(n))).map((p) => p.i));
  }, [points, q, topic]);

  const domains = useMemo(() => {
    if (!points) return [];
    const m = new Map<string, { name: string; req: boolean; n: number }>();
    for (const p of points) m.set(p.domainId, { name: p.domain, req: p.req, n: (m.get(p.domainId)?.n ?? 0) + 1 });
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }));
  }, [points]);

  const option = useCallback(
    ({ hex, mode }: ChartTheme) => {
      if (!points) return {};
      const colorOf = (id: string, req: boolean) => (id === "none" ? hex.unavailable : domainHex(id, mode, req));
      const dimmed = !!highlighted;
      const series = domains.map(([id, d]) => {
        const pts = points.filter((p) => p.domainId === id);
        return dim === "2d"
          ? {
              name: d.name,
              type: "scatter",
              large: false,
              symbolSize: 4,
              data: pts.map((p) => ({ value: [p.x, p.y], i: p.i })),
              itemStyle: { color: colorOf(id, d.req), opacity: dimmed ? 0.12 : 0.72 },
              emphasis: { scale: 2.2, itemStyle: { opacity: 1, borderColor: hex.text, borderWidth: 1 } },
            }
          : {
              name: d.name,
              type: "scatter3D",
              symbolSize: 3,
              data: pts.map((p) => ({ value: d3![p.i], i: p.i })),
              itemStyle: { color: colorOf(id, d.req), opacity: dimmed ? 0.12 : 0.8 },
            };
      });
      if (highlighted?.size) {
        const hp = points.filter((p) => highlighted.has(p.i));
        series.push(
          (dim === "2d"
            ? { name: "Match", type: "scatter", symbolSize: 7, z: 10, data: hp.map((p) => ({ value: [p.x, p.y], i: p.i, itemStyle: { color: colorOf(p.domainId, p.req) } })), itemStyle: { borderColor: hex.text, borderWidth: 1, opacity: 1 } }
            : { name: "Match", type: "scatter3D", symbolSize: 6, data: hp.map((p) => ({ value: d3![p.i], i: p.i, itemStyle: { color: colorOf(p.domainId, p.req) } })), itemStyle: { opacity: 1 } }) as never,
        );
      }
      if (sel && dim === "2d")
        series.push({ name: "Selected", type: "scatter", symbolSize: 14, z: 20, data: [{ value: [sel.x, sel.y], i: sel.i }], itemStyle: { color: "transparent", borderColor: hex.text, borderWidth: 2, opacity: 1 } } as never);
      const tip = {
        ...base(hex).tooltip,
        formatter: (p: { data: { i: number } }) => {
          const pt = points[p.data.i];
          if (!pt) return "";
          return `<div style="font-weight:600;max-width:300px;white-space:normal">${esc(pt.text)}</div><div style="opacity:.75;margin-top:2px">${esc(pt.topicName)}</div><div style="opacity:.55;font-size:11px">${esc(pt.domain)}</div>`;
        },
      };
      return dim === "2d"
        ? {
            ...base(hex),
            animation: false,
            tooltip: tip,
            grid: { left: 8, right: 8, top: 8, bottom: 8 },
            xAxis: { type: "value", show: false, scale: true },
            yAxis: { type: "value", show: false, scale: true },
            dataZoom: [{ type: "inside", xAxisIndex: 0, filterMode: "none" }, { type: "inside", yAxisIndex: 0, filterMode: "none" }],
            series,
          }
        : {
            ...base(hex),
            tooltip: tip,
            grid3D: {
              boxWidth: 100, boxDepth: 100, boxHeight: 100,
              axisLine: { lineStyle: { color: hex.border } }, axisPointer: { show: false },
              splitLine: { lineStyle: { color: hex.grid } }, axisLabel: { show: false }, axisTick: { show: false },
              viewControl: { autoRotate: false, distance: 210 }, environment: "none", light: { main: { intensity: 1 } },
            },
            xAxis3D: { type: "value", name: "", scale: true }, yAxis3D: { type: "value", name: "", scale: true }, zAxis3D: { type: "value", name: "", scale: true },
            series,
          };
    },
    [points, d3, domains, dim, highlighted, sel],
  );

  const loading = !points && !proj.error && !stm.error;
  const error = proj.error ?? stm.error ?? skills.error ?? tasks.error;

  return (
    <Card className="relative overflow-hidden">
      {error ? (
        <ErrorState title="Projection unavailable">{String((error as Error).message)}. Run <code>npm run data:project</code>.</ErrorState>
      ) : loading ? (
        <Skeleton className="h-[calc(100dvh-16.5rem)] min-h-[520px] rounded-none" />
      ) : (
        <EChart
          key={`${side}-${dim}`}
          gl={dim === "3d"}
          option={option}
          height="calc(100dvh - 16.5rem)"
          className="min-h-[520px]"
          ariaLabel={`UMAP ${dim} projection of ${side} statement embeddings coloured by domain`}
          onEvents={{ click: (p) => { const i = (p as { data?: { i?: number } }).data?.i; if (i !== undefined && points?.[i]) setSel(points[i]!); } }}
        />
      )}

      <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-wrap items-start gap-2">
        <div className="glass-strong pointer-events-auto flex flex-wrap items-center gap-1.5 rounded-full p-1.5">
          <Segmented label="Statements" value={side} onChange={(v) => (setSide(v), setTopic(""), setSel(null))} options={[{ value: "skill", label: "Skills" }, { value: "task", label: "Tasks" }]} className="border-0 bg-transparent p-0" />
          <span className="h-5 w-px bg-border" />
          <Segmented label="Dimensions" value={dim} onChange={setDim} options={[{ value: "2d", label: <><Square /> 2D</> }, { value: "3d", label: <><Box /> 3D</> }]} className="border-0 bg-transparent p-0" />
          <span className="h-5 w-px bg-border" />
          <SearchInput value={q} onChange={(e) => setQ(e.target.value)} placeholder="Highlight statements…" className="w-56 [&_input]:border-0 [&_input]:bg-transparent" aria-label="Highlight statements" />
        </div>
        {highlighted && (
          <div className="glass-strong pointer-events-auto flex h-11 items-center gap-2 rounded-full pr-1.5 pl-4 text-[13px] text-fg-2">
            <span className="num">{fmt.int(highlighted.size)}</span> highlighted
            {topic && <span className="max-w-[200px] truncate text-muted">in {topics.find(([id]) => id === topic)?.[1].name}</span>}
            <button onClick={() => (setQ(""), setTopic(""))} aria-label="Clear highlight" className="flex size-8 items-center justify-center rounded-full text-muted hover:bg-surface-3 hover:text-fg"><X className="size-3.5" /></button>
          </div>
        )}
        <div className="ml-auto pointer-events-auto">
          <Tip content={<>UMAP squeezes 4,096-dimensional Qwen3 embeddings into {dim === "2d" ? "two" : "three"} dimensions. Nearby points are usually similar, but distances and cluster sizes are distorted. Colours are the team&apos;s Leiden domains. The projection was computed for this interface (PCA 50 → UMAP, cosine, 15 neighbours, seed 42) and is not part of the pipeline.</>} side="left">
            <button type="button" aria-label="How to read this map" className="glass-strong flex h-11 items-center gap-2 rounded-full px-4 text-[13px] text-muted hover:text-fg"><Info className="size-4" /> How to read this map</button>
          </Tip>
        </div>
      </div>

      <div className="glass-strong absolute bottom-3 left-3 max-w-[calc(100%-1.5rem)] rounded-2xl px-4 py-2.5 lg:max-w-[60%]">
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {domains.map(([id, d]) => (
            <span key={id} className="inline-flex items-center gap-1.5 text-xs text-fg-2"><Dot color={id === "none" ? "var(--unavailable)" : domainColor(id, d.req)} />{d.name}<span className="num text-faint">{fmt.int(d.n)}</span></span>
          ))}
        </div>
      </div>

      {sel ? (
        <div className="glass-raised rise absolute top-20 right-3 w-[min(340px,calc(100%-1.5rem))] space-y-3 rounded-[20px] p-5">
          <div className="flex items-start justify-between gap-2">
            <span className="text-xs text-muted">{side === "skill" ? "Skill statement" : "Task statement"}</span>
            <button onClick={() => setSel(null)} aria-label="Clear selection" className="-mt-1 -mr-1 flex size-7 items-center justify-center rounded-full text-faint hover:bg-surface-3 hover:text-fg"><X className="size-3.5" /></button>
          </div>
          <p className="text-[15px] leading-relaxed text-fg">{sel.text}</p>
          {sel.extra && <div className="text-xs text-faint">{sel.extra}</div>}
          <div className="space-y-0.5 border-t border-border pt-3 text-[13px]">
            {sel.topic === "-1" ? <div className="text-fg-2">Unassigned (removed noise topic)</div> : <Link className="font-medium text-accent hover:underline" href={`/taxonomy/${side === "skill" ? "skills" : "tasks"}/${sel.topic}`}>{sel.topicName}</Link>}
            <div className="text-xs text-faint">{sel.group} · {sel.domain}</div>
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
            <button className="text-muted hover:text-fg" onClick={() => setTopic(sel.topic)}>Highlight this topic</button>
            {side === "task" && <Link className="text-muted hover:text-fg" href={`/postings/${sel.id.split("_")[1]}?task=${sel.id}`}>Open source posting</Link>}
          </div>
        </div>
      ) : null}
    </Card>
  );
}

function esc(s: string) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

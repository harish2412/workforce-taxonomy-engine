"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { ChevronRight, Download, Network, Rows3, X } from "lucide-react";
import type { TaxonomyModel, TaxTopic } from "@/lib/taxonomy-view";
import { Card } from "@/components/ui/card";
import { Dot } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/dialog";
import { DataTable } from "@/components/common/data-table";
import { EmptyState } from "@/components/common/states";
import { EChart, base, type ChartTheme } from "@/components/charts/echart";
import { TopicInspector } from "./inspector";
import { QualityBadge } from "./quality";
import { domainColor, domainHex } from "@/lib/colors";
import { normalize } from "@/lib/search";
import { download, toCSV } from "@/lib/export";
import { cn, fmt } from "@/lib/utils";

type Side = "skills" | "tasks";
type View = "graph" | "table";
type Node = { kind: "domain" | "group" | "topic"; id: string };

/**
 * One explorer for both taxonomies. Skills | Tasks switches the model; a single primary visualization (radial
 * hierarchy or table) is shown at a time; topic detail opens in a contextual drawer.
 */
export function TaxonomyExplorer({ models }: { models: Record<"skill" | "task", TaxonomyModel> }) {
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const side: Side = sp.get("side") === "tasks" ? "tasks" : "skills";
  const model = models[side === "skills" ? "skill" : "task"];
  const view: View = sp.get("view") === "table" ? "table" : "graph";
  const domain = sp.get("domain") ?? "";
  const group = sp.get("group") ?? "";
  const quality = sp.get("quality") ?? "";
  const selected = sp.get("topic");
  const [q, setQ] = useState("");

  const set = useCallback(
    (patch: Record<string, string | null>) => {
      const n = new URLSearchParams(sp.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (v) n.set(k, v);
        else n.delete(k);
      }
      router.replace(`${pathname}?${n.toString()}`, { scroll: false });
    },
    [sp, router, pathname],
  );
  const reqDomains = useMemo(() => new Set(model.requirementDomains), [model.requirementDomains]);
  const groupDomain = group ? model.groups.find((g) => g.id === group)?.domainId : undefined;
  const activeDomain = domain || groupDomain || "";

  const searched = useMemo(() => {
    const nq = normalize(q);
    return model.topics.filter((t) => (!quality || t.quality === quality) && (!nq || normalize(`${t.name} ${t.description ?? ""} ${t.group} ${t.id}`).includes(nq)));
  }, [model.topics, quality, q]);
  // A search always spans the whole taxonomy; domain and group narrow browsing, not searching.
  const filtered = useMemo(() => (q.trim() ? searched : searched.filter((t) => (!activeDomain || t.domainId === activeDomain) && (!group || t.groupId === group))), [q, searched, activeDomain, group]);

  const topic = selected ? model.topics.find((t) => t.id === selected) : undefined;
  const select = (t: TaxTopic) => set({ topic: t.id });
  const onNode = (n: Node) => {
    if (n.kind === "topic") set({ topic: n.id });
    else if (n.kind === "domain") set({ domain: n.id, group: null });
    else set({ group: n.id, domain: model.groups.find((g) => g.id === n.id)?.domainId ?? null });
  };

  const domainList = useMemo(
    () =>
      model.domains
        .map((d) => ({ ...d, n: searched.filter((t) => t.domainId === d.id).length }))
        .filter((d) => d.n > 0)
        .sort((a, b) => Number(reqDomains.has(a.id)) - Number(reqDomains.has(b.id))),
    [model.domains, searched, reqDomains],
  );

  return (
    <div>
      <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center">
        <Segmented<Side>
          label="Taxonomy"
          size="md"
          value={side}
          onChange={(v) => {
            setQ("");
            const n = new URLSearchParams();
            if (v === "tasks") n.set("side", "tasks");
            if (view === "table") n.set("view", "table");
            router.replace(`${pathname}?${n.toString()}`, { scroll: false });
          }}
          options={[
            { value: "skills", label: "Skills" },
            { value: "tasks", label: "Tasks" },
          ]}
        />
        <SearchInput
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={`Search ${model.topics.length} ${side === "skills" ? "skill" : "task"} topics`}
          className="w-full lg:max-w-md lg:flex-1 [&_input]:h-10"
          aria-label="Filter topics"
        />
        <div className="flex items-center gap-2 lg:ml-auto">
          <span className="num text-[13px] text-muted">
            {filtered.length} topics · {fmt.int(filtered.reduce((a, t) => a + t.size, 0))} statements
          </span>
          <Segmented<View>
            label="View"
            value={view}
            onChange={(v) => set({ view: v === "graph" ? null : v })}
            options={[
              { value: "graph", label: <><Network /> Graph</> },
              { value: "table", label: <><Rows3 /> Table</> },
            ]}
          />
        </div>
      </div>

      {view === "table" && (
      <div role="group" aria-label="Domain" className="-mx-1 mb-5 flex gap-1.5 overflow-x-auto px-1 pb-1">
        <Chip on={!activeDomain} onClick={() => set({ domain: null, group: null })}>All domains</Chip>
        {domainList.map((d) => (
          <Chip key={d.id} on={activeDomain === d.id} onClick={() => set({ domain: activeDomain === d.id ? null : d.id, group: null })}>
            <Dot color={domainColor(d.id, reqDomains.has(d.id))} />
            {d.name}
          </Chip>
        ))}
        {(quality || group) && (
          <Chip on={false} onClick={() => set({ quality: null, group: null })}>
            <X className="size-3" /> Clear filters
          </Chip>
        )}
      </div>
      )}

      {filtered.length === 0 ? (
        <Card>
          <EmptyState title="No topics match">Try a broader search or choose another domain.</EmptyState>
        </Card>
      ) : view === "table" ? (
        <Card className="overflow-hidden">
          <div className="flex items-center justify-end px-4 pt-3">
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                download(
                  `${model.side}-topics.csv`,
                  toCSV(filtered.map((t) => ({ id: t.id, name: t.name, group: t.group, domain: t.domain, statements: t.size, postings: t.postings, quality: t.quality ?? "", [`${t.refLabel}_coverage_0.7`]: t.refCoverage ?? "" }))),
                  "text/csv",
                )
              }
            >
              <Download /> Export CSV
            </Button>
          </div>
          <TopicTable model={model} topics={filtered} onSelect={select} selected={selected} />
        </Card>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_400px]">
          <Card className="relative overflow-hidden">
            <Sunburst model={model} topics={filtered} domain={q.trim() ? "" : activeDomain} group={q.trim() ? "" : group} selected={selected} onNode={onNode} />
          </Card>
          <LevelList model={model} topics={filtered} searching={!!q} domain={activeDomain} group={group} selected={selected} reqDomains={reqDomains} onNode={onNode} onUp={(to) => set(to === "all" ? { domain: null, group: null } : { group: null })} />
        </div>
      )}
      {model.note && model.side === "skill" && <p className="mt-4 max-w-3xl text-xs leading-relaxed text-faint">{model.note}</p>}

      <Sheet open={!!topic} onOpenChange={(v) => !v && set({ topic: null })} title={model.side === "skill" ? "Skill topic" : "Task topic"}>
        {topic && <TopicInspector topic={topic} model={model} />}
      </Sheet>
    </div>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "inline-flex h-8 shrink-0 items-center gap-2 rounded-full border px-3.5 text-[13px] whitespace-nowrap transition-[background,color,border] duration-200",
        on ? "border-transparent bg-raised text-fg shadow-[0_1px_2px_rgb(0_0_0/0.12),0_4px_12px_-6px_rgb(0_0_0/0.25)]" : "border-border bg-surface-2 text-muted backdrop-blur-md hover:text-fg",
      )}
    >
      {children}
    </button>
  );
}

/** The current level of the hierarchy as a readable, keyboard-accessible list, in step with the radial view. */
function LevelList({
  model,
  topics,
  searching,
  domain,
  group,
  selected,
  reqDomains,
  onNode,
  onUp,
}: {
  model: TaxonomyModel;
  topics: TaxTopic[];
  searching: boolean;
  domain: string;
  group: string;
  selected: string | null;
  reqDomains: Set<string>;
  onNode: (n: Node) => void;
  onUp: (to: "all" | "domain") => void;
}) {
  const d = model.domains.find((x) => x.id === domain);
  const g = model.groups.find((x) => x.id === group);
  const level: "domain" | "group" | "topic" = searching || group ? "topic" : domain ? "group" : "domain";
  const rows = useMemo(() => {
    const sum = (ts: TaxTopic[]) => ts.reduce((a, t) => a + t.size, 0);
    if (level === "topic") return [...topics].sort((a, b) => b.size - a.size).map((t) => ({ kind: "topic" as const, id: t.id, name: t.name, n: t.size, sub: searching ? t.group : `${fmt.int(t.postings)} postings`, color: domainColor(t.domainId, reqDomains.has(t.domainId)) }));
    if (level === "group") {
      const ids = [...new Set(topics.map((t) => t.groupId))];
      return ids
        .map((id) => {
          const ts = topics.filter((t) => t.groupId === id);
          return { kind: "group" as const, id, name: ts[0]!.group, n: sum(ts), sub: plural(ts.length, "topic"), color: domainColor(domain, reqDomains.has(domain)) };
        })
        .sort((a, b) => b.n - a.n);
    }
    const ids = [...new Set(topics.map((t) => t.domainId))];
    return ids
      .map((id) => {
        const ts = topics.filter((t) => t.domainId === id);
        const req = reqDomains.has(id);
        return { kind: "domain" as const, id, name: ts[0]!.domain, n: sum(ts), sub: `${plural(new Set(ts.map((t) => t.groupId)).size, "group")} · ${plural(ts.length, "topic")}${req ? " · excluded from plans" : ""}`, color: domainColor(id, req), req };
      })
      .sort((a, b) => Number(!!a.req) - Number(!!b.req) || b.n - a.n);
  }, [level, topics, searching, domain, reqDomains]);
  const max = Math.max(1, ...rows.map((r) => r.n));

  return (
    <Card className="flex h-[max(540px,calc(100dvh-19rem))] flex-col overflow-hidden">
      <nav aria-label="Hierarchy" className="flex min-h-14 flex-wrap items-center gap-1 px-5 py-3 text-[13px]">
        {searching ? (
          <span className="font-medium text-fg">Matching topics</span>
        ) : (
          <>
            <button type="button" onClick={() => onUp("all")} className={cn("rounded-full px-1.5 py-0.5", d ? "text-muted hover:text-fg" : "font-medium text-fg")}>
              All domains
            </button>
            {d && (
              <>
                <ChevronRight className="size-3.5 text-faint" />
                <button type="button" onClick={() => onUp("domain")} className={cn("max-w-[220px] truncate rounded-full px-1.5 py-0.5", g ? "text-muted hover:text-fg" : "font-medium text-fg")}>
                  {d.name}
                </button>
              </>
            )}
            {g && (
              <>
                <ChevronRight className="size-3.5 text-faint" />
                <span className="max-w-[220px] truncate px-1.5 font-medium text-fg">{g.name}</span>
              </>
            )}
          </>
        )}
      </nav>
      {g?.description && !searching && <p className="-mt-1 px-6 pb-3 text-xs leading-relaxed text-muted">{g.description}</p>}
      <ul className="min-h-0 flex-1 overflow-y-auto px-2.5 pb-3">
        {rows.map((r) => (
          <li key={`${r.kind}-${r.id}`}>
            <button
              type="button"
              onClick={() => onNode({ kind: r.kind, id: r.id })}
              aria-pressed={r.kind === "topic" ? selected === r.id : undefined}
              className={cn("group grid w-full grid-cols-[1fr_auto] items-center gap-x-3 rounded-2xl px-3 py-2.5 text-left transition-colors", r.kind === "topic" && selected === r.id ? "bg-accent/12" : "hover:bg-surface-3")}
            >
              <span className="min-w-0">
                <span className="flex items-center gap-2">
                  <Dot color={r.color} />
                  <span className="truncate text-[14px] text-fg-2 group-hover:text-fg">{r.name}</span>
                </span>
                <span className="mt-1.5 ml-4 block h-[3px] overflow-hidden rounded-full bg-surface-3">
                  <span className="block h-full rounded-full opacity-80 transition-[width] duration-500" style={{ width: `${(r.n / max) * 100}%`, background: r.color }} />
                </span>
                <span className="mt-1 ml-4 block truncate text-xs text-faint">{r.sub}</span>
              </span>
              <span className="flex items-center gap-1 text-xs text-muted">
                <span className="num">{fmt.int(r.n)}</span>
                {r.kind !== "topic" && <ChevronRight className="size-3.5 text-faint transition-transform group-hover:translate-x-0.5" />}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <div className="px-6 pb-4 text-2xs text-faint">Numbers are statements. Select a {level === "topic" ? "topic to see its evidence" : level === "group" ? "group to see its topics" : "domain to see its groups"}.</div>
    </Card>
  );
}

function Sunburst({ model, topics, domain, group, selected, onNode }: { model: TaxonomyModel; topics: TaxTopic[]; domain: string; group: string; selected: string | null; onNode: (n: Node) => void }) {
  const byKey = useMemo(() => new Map(topics.map((t) => [t.key, t])), [topics]);
  const option = useCallback(
    ({ hex, mode }: ChartTheme) => {
      const req = new Set(model.requirementDomains);
      const leaf = (t: TaxTopic) => ({
        name: t.name,
        value: t.size,
        key: t.key,
        node: { kind: "topic", id: t.id },
        itemStyle: t.id === selected ? { borderColor: hex.text, borderWidth: 2 } : undefined,
      });
      const groupsOf = (ts: TaxTopic[], color: string) =>
        [...new Set(ts.map((t) => t.groupId))].map((gid) => {
          const gts = ts.filter((t) => t.groupId === gid).sort((a, b) => b.size - a.size);
          return { name: gts[0]!.group, node: { kind: "group", id: gid }, itemStyle: { color }, children: gts.map(leaf) };
        });
      let data: unknown[];
      if (group) {
        const color = domainHex(domain, mode, req.has(domain));
        data = groupsOf(topics, color);
      } else if (domain) {
        data = groupsOf(topics, domainHex(domain, mode, req.has(domain)));
      } else {
        data = model.domains
          .map((d) => {
            const ts = topics.filter((t) => t.domainId === d.id);
            if (!ts.length) return null;
            const color = domainHex(d.id, mode, req.has(d.id));
            return { name: d.name, node: { kind: "domain", id: d.id }, itemStyle: { color }, children: groupsOf(ts, color) };
          })
          .filter(Boolean);
      }
      const three = !domain && !group;
      return {
        ...base(hex),
        animationDurationUpdate: 700,
        tooltip: {
          ...base(hex).tooltip,
          formatter: (p: { data: { key?: string; name: string }; value: number; treePathInfo: { name: string }[] }) => {
            const t = p.data.key ? byKey.get(p.data.key) : undefined;
            return t
              ? `<div style="font-weight:600">${esc(t.name)}</div><div style="opacity:.7;font-size:11px">${esc(t.group)}</div><div style="margin-top:4px">${fmt.int(t.size)} statements · ${fmt.int(t.postings)} postings</div>`
              : `<div style="font-weight:600">${esc(p.data.name)}</div><div>${fmt.int(p.value)} statements</div>`;
          },
        },
        series: [
          {
            type: "sunburst",
            data,
            radius: ["16%", "96%"],
            sort: undefined,
            nodeClick: false,
            emphasis: { focus: "ancestor" },
            itemStyle: { borderColor: mode === "dark" ? "#0b0f1f" : "#f6f7fc", borderWidth: 2, borderRadius: 4 },
            label: { color: hex.text, fontSize: 11, minAngle: 9, overflow: "truncate", fontFamily: "var(--font-geist-sans), ui-sans-serif" },
            levels: three
              ? [
                  {},
                  { r0: "16%", r: "40%", label: { rotate: "tangential", fontWeight: 600, fontSize: 11.5, minAngle: 14, width: 90 }, itemStyle: { opacity: 0.95 } },
                  { r0: "40%", r: "70%", label: { rotate: "radial", fontSize: 10.5, minAngle: 7, width: 96 }, itemStyle: { opacity: mode === "dark" ? 0.8 : 0.72 } },
                  { r0: "70%", r: "96%", label: { show: false }, itemStyle: { opacity: mode === "dark" ? 0.6 : 0.48 } },
                ]
              : [
                  {},
                  { r0: "16%", r: "46%", label: { rotate: "tangential", fontWeight: 600, fontSize: 11.5, minAngle: 12, width: 110 }, itemStyle: { opacity: 0.9 } },
                  { r0: "46%", r: "96%", label: { rotate: "radial", fontSize: 10.5, minAngle: 5, width: 150 }, itemStyle: { opacity: mode === "dark" ? 0.72 : 0.6 } },
                ],
          },
        ],
      };
    },
    [model, topics, domain, group, selected, byKey],
  );
  const d = model.domains.find((x) => x.id === domain);
  const g = model.groups.find((x) => x.id === group);
  return (
    <div className="relative">
      <EChart
        option={option}
        height="max(540px, calc(100dvh - 19rem))"
        ariaLabel={`${model.side} taxonomy as a radial hierarchy: domains, groups and topics sized by statements`}
        onEvents={{
          click: (p) => {
            const n = (p as { data?: { node?: Node } }).data?.node;
            if (n) onNode(n);
          },
        }}
      />
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
        <div className="max-w-[120px] text-center">
          <div className="num text-[22px] leading-none font-semibold tracking-tight text-fg">{topics.length}</div>
          <div className="mt-1 line-clamp-2 text-[11px] leading-tight text-muted">{g ? g.name : d ? d.name : topics.length === 1 ? "topic" : "topics"}</div>
        </div>
      </div>
    </div>
  );
}

const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? "" : "s"}`;

function esc(s: string) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

function TopicTable({ model, topics, onSelect, selected }: { model: TaxonomyModel; topics: TaxTopic[]; onSelect: (t: TaxTopic) => void; selected: string | null }) {
  const req = useMemo(() => new Set(model.requirementDomains), [model.requirementDomains]);
  const columns = useMemo<ColumnDef<TaxTopic, unknown>[]>(
    () => [
      { accessorKey: "name", header: "Topic", cell: (c) => <span className="font-medium text-fg">{String(c.getValue())}</span> },
      {
        accessorKey: "group",
        header: "Group",
        cell: (c) => (
          <span className="flex min-w-0 items-center gap-2 text-xs">
            <Dot color={domainColor(c.row.original.domainId, req.has(c.row.original.domainId))} />
            <span className="truncate">{c.row.original.group}</span>
          </span>
        ),
      },
      { accessorKey: "size", header: "Statements", meta: { align: "right" }, cell: (c) => <span className="num">{fmt.int(c.getValue())}</span> },
      { accessorKey: "postings", header: "Postings", meta: { align: "right" }, cell: (c) => <span className="num">{fmt.int(c.getValue())}</span> },
      { accessorKey: "refCoverage", header: `${model.side === "skill" ? "ESCO" : "O*NET"} ≥ 0.7`, meta: { align: "right" }, cell: (c) => <span className="num">{fmt.pct0(c.getValue())}</span>, sortUndefined: "last" },
      { accessorKey: "quality", header: "Quality", cell: (c) => <QualityBadge quality={c.row.original.quality} /> },
    ],
    [model.side, req],
  );
  return <DataTable caption={`${model.side} topics`} data={topics} columns={columns} getRowId={(t) => t.id} onRowClick={onSelect} selectedId={selected} height="calc(100dvh - 22rem)" initialSort={[{ id: "size", desc: true }]} />;
}

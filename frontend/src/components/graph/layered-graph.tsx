"use client";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { memo, useEffect, useMemo, useState } from "react";
import { Skeleton } from "@/components/ui/misc";
import { cn } from "@/lib/utils";

export type GKind = "initiative" | "task" | "skill";
export interface GNode {
  id: string;
  label: string;
  kind: GKind;
  layer: number;
  sub?: string;
  color?: string;
  badge?: string;
}
export interface GEdge {
  id: string;
  source: string;
  target: string;
  /** 0..1, drives stroke width and opacity */
  weight: number;
  label?: string;
  title?: string;
}

type NData = GNode & { active: boolean; dim: boolean } & Record<string, unknown>;
const KIND_VAR: Record<GKind, string> = { initiative: "var(--initiative)", task: "var(--task)", skill: "var(--skill)" };

const GraphNode = memo(function GraphNode({ data }: NodeProps<Node<NData>>) {
  const c = KIND_VAR[data.kind];
  return (
    <div
      className={cn(
        "relative w-[232px] rounded-2xl border bg-raised px-3.5 py-2.5 text-left shadow-panel backdrop-blur-xl transition-[opacity,box-shadow] duration-300",
        data.active ? "border-transparent" : "border-border hover:border-border-strong",
        data.dim && "opacity-35",
        data.kind === "initiative" && "w-[260px] py-3",
      )}
      style={data.active ? { boxShadow: `0 0 0 1.5px ${c}, var(--shadow-lg)` } : undefined}
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !min-w-0 !border-0" style={{ background: c }} isConnectable={false} />
      <div className="flex items-center gap-1.5 text-[11px] font-medium capitalize" style={{ color: c }}>
        <span className="size-1.5 rounded-full" style={{ background: data.color ?? c }} />
        {data.kind}
        {data.badge && <span className="num ml-auto font-medium tracking-normal text-faint normal-case">{data.badge}</span>}
      </div>
      <div className={cn("mt-0.5 line-clamp-2 text-[12.5px] leading-snug font-medium text-fg", data.kind === "initiative" && "line-clamp-3 text-[13px]")}>{data.label}</div>
      {data.sub && <div className="mt-0.5 truncate text-[10.5px] text-muted">{data.sub}</div>}
      <Handle type="source" position={Position.Right} className="!size-1.5 !min-w-0 !border-0" style={{ background: c }} isConnectable={false} />
    </div>
  );
});
const nodeTypes = { g: GraphNode };

async function layout(nodes: GNode[], edges: GEdge[], layerGap: number) {
  const ELK = (await import("elkjs/lib/elk.bundled.js")).default;
  const elk = new ELK();
  const res = await elk.layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "RIGHT",
      "elk.layered.spacing.nodeNodeBetweenLayers": String(layerGap),
      "elk.spacing.nodeNode": "12",
      "elk.layered.crossingMinimization.strategy": "LAYER_SWEEP",
      "elk.layered.nodePlacement.strategy": "BRANDES_KOEPF",
      "elk.partitioning.activate": "true",
    },
    children: nodes.map((n) => ({
      id: n.id,
      width: n.kind === "initiative" ? 260 : 232,
      height: n.kind === "initiative" ? 104 : n.sub ? 78 : 60,
      layoutOptions: { "elk.partitioning.partition": String(n.layer) },
    })),
    edges: edges.map((e) => ({ id: e.id, sources: [e.source], targets: [e.target] })),
  });
  const pos = new Map((res.children ?? []).map((c) => [c.id, { x: c.x ?? 0, y: c.y ?? 0 }]));
  return pos;
}

function Inner({ nodes, edges, selected, onSelectNode, onSelectEdge, selectedEdge, height, minFitZoom = 0.62, layerGap = 150 }: Props) {
  const [pos, setPos] = useState<Map<string, { x: number; y: number }> | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const rf = useReactFlow();
  const key = useMemo(() => nodes.map((n) => n.id).join("|") + "#" + edges.map((e) => e.id).join("|"), [nodes, edges]);

  useEffect(() => {
    let live = true;
    layout(nodes, edges, layerGap).then((p) => {
      if (!live) return;
      setPos(p);
      // fit after React Flow has measured the freshly positioned nodes
      setTimeout(() => live && void rf.fitView({ padding: 0.1, duration: 250, minZoom: minFitZoom }), 80);
    });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- re-layout only when the graph's membership changes
  }, [key]);

  const focus = hover ?? selected ?? null;
  const neighbours = useMemo(() => {
    if (!focus) return null;
    const s = new Set([focus]);
    for (const e of edges) {
      if (e.source === focus) s.add(e.target);
      if (e.target === focus) s.add(e.source);
    }
    return s;
  }, [focus, edges]);

  const rfNodes: Node<NData>[] = useMemo(
    () =>
      pos
        ? nodes.map((n) => ({
            id: n.id,
            type: "g",
            position: pos.get(n.id) ?? { x: 0, y: 0 },
            data: { ...n, active: n.id === selected, dim: !!neighbours && !neighbours.has(n.id) },
            draggable: false,
            connectable: false,
            selectable: true,
          }))
        : [],
    [pos, nodes, selected, neighbours],
  );
  const rfEdges: Edge[] = useMemo(
    () =>
      edges.map((e) => {
        const on = !focus || e.source === focus || e.target === focus;
        const sel = e.id === selectedEdge;
        const tgt = nodes.find((n) => n.id === e.target);
        const col = tgt ? KIND_VAR[tgt.kind] : "var(--border-strong)";
        return {
          id: e.id,
          source: e.source,
          target: e.target,
          type: "default",
          label: sel || (focus && on) ? e.label : undefined,
          labelStyle: { fill: "var(--text-2)", fontSize: 10.5, fontWeight: 500 },
          labelBgStyle: { fill: "var(--raised)" },
          labelBgBorderRadius: 6,
          labelBgPadding: [5, 3] as [number, number],
          style: {
            stroke: sel ? "var(--accent)" : on ? col : "var(--border)",
            strokeWidth: sel ? 3 : 1 + e.weight * 3,
            opacity: on ? 0.35 + e.weight * 0.6 : 0.12,
          },
          interactionWidth: 14,
        };
      }),
    [edges, focus, selectedEdge, nodes],
  );

  return (
    <div className="relative w-full" style={{ height }}>
      {!pos && <Skeleton className="absolute inset-0" />}
      <ReactFlow
        nodes={rfNodes}
        edges={rfEdges}
        nodeTypes={nodeTypes}
        onNodeClick={(_, n) => onSelectNode?.(n.id)}
        onEdgeClick={(_, e) => onSelectEdge?.(e.id)}
        onNodeMouseEnter={(_, n) => setHover(n.id)}
        onNodeMouseLeave={() => setHover(null)}
        onPaneClick={() => onSelectNode?.(null)}
        fitView
        fitViewOptions={{ minZoom: minFitZoom, padding: 0.12 }}
        minZoom={0.15}
        maxZoom={1.8}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable
        aria-label="Graph"
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="var(--grid)" />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}

interface Props {
  nodes: GNode[];
  edges: GEdge[];
  selected?: string | null;
  selectedEdge?: string | null;
  onSelectNode?: (id: string | null) => void;
  onSelectEdge?: (id: string) => void;
  height: number | string;
  /** Keeps labels legible: large graphs open zoomed in and can be panned. */
  minFitZoom?: number;
  /** Horizontal gap between layers (px). */
  layerGap?: number;
}

/** Layered graph (ELK "layered") used for task→skill bipartite views and initiative→task→skill plans. */
export function LayeredGraph(p: Props) {
  return (
    <ReactFlowProvider>
      <Inner {...p} />
    </ReactFlowProvider>
  );
}

"use client";
import { useMemo } from "react";
import { LayeredGraph, type GEdge, type GNode } from "@/components/graph/layered-graph";
import { domainColor } from "@/lib/colors";
import { fmt } from "@/lib/utils";

export interface PlanGraphInput {
  initiative: string;
  tasks: { id: string; name: string; rank: number; score: number | null; sub?: string; domainId?: string }[];
  skills: { id: number; name: string; rank: number; score: number | null; sub?: string; domainId?: string }[];
  /** task→skill links: genuine linked_task from a full plan, or mapping affinity among returned items. */
  links: { taskId: string; skillId: number; weight: number; label: string }[];
}

export function PlanGraph({ g, height = 520, onSelect, selected }: { g: PlanGraphInput; height?: number | string; onSelect?: (id: string | null) => void; selected?: string | null }) {
  const { nodes, edges } = useMemo(() => {
    const nodes: GNode[] = [{ id: "init", label: g.initiative, kind: "initiative", layer: 0 }];
    const edges: GEdge[] = [];
    for (const t of g.tasks) {
      nodes.push({ id: `t:${t.id}`, label: t.name, kind: "task", layer: 1, sub: t.sub, color: t.domainId ? domainColor(t.domainId) : undefined, badge: `#${t.rank}${t.score != null ? ` · ${fmt.score(t.score)}` : ""}` });
      edges.push({ id: `init~${t.id}`, source: "init", target: `t:${t.id}`, weight: t.score != null ? Math.max(0.15, (t.score - 0.4) / 0.45) : Math.max(0.2, 1 - (t.rank - 1) * 0.18), label: t.score != null ? fmt.score(t.score) : `#${t.rank}` });
    }
    for (const s of g.skills)
      nodes.push({ id: `s:${s.id}`, label: s.name, kind: "skill", layer: 2, sub: s.sub, color: s.domainId ? domainColor(s.domainId) : undefined, badge: `#${s.rank}${s.score != null ? ` · ${fmt.score(s.score)}` : ""}` });
    const have = new Set(nodes.map((n) => n.id));
    for (const l of g.links)
      if (have.has(`t:${l.taskId}`) && have.has(`s:${l.skillId}`))
        edges.push({ id: `${l.taskId}~${l.skillId}`, source: `t:${l.taskId}`, target: `s:${l.skillId}`, weight: l.weight, label: l.label });
    // Skills without a link still need an anchor so ELK keeps them in the right column.
    for (const s of g.skills) if (!edges.some((e) => e.target === `s:${s.id}`)) edges.push({ id: `init~s${s.id}`, source: "init", target: `s:${s.id}`, weight: 0.1, label: "direct" });
    return { nodes, edges };
  }, [g]);
  return <LayeredGraph nodes={nodes} edges={edges} height={height} selected={selected} onSelectNode={onSelect} minFitZoom={0.55} layerGap={90} />;
}

import type { PostingMeta, SkillsFile, TasksFile, WorkforceFile } from "@/schemas/snapshot";
import type { RelIndex } from "./relationships";
import { decodeSkillStatements } from "./data/decode";
import type { z } from "zod";
import type { SkillStatementsFile } from "@/schemas/snapshot";

/** One shape for both taxonomies so the explorer, treemap and inspector are shared. Built on the server. */
export interface TaxTopic {
  key: string;
  id: string;
  name: string;
  description: string | null;
  size: number;
  postings: number;
  groupId: string;
  group: string;
  domainId: string;
  domain: string;
  quality: string | null;
  status: string;
  isRequirement: boolean;
  eligible: boolean;
  refLabel: string;
  refCoverage: number | null;
  refNearest: string[];
  examples: string[];
  related: { id: string; name: string; affinity: number; shared: number }[];
  families: { family: string; count: number }[];
  hierarchyFit: { simOwnGroup: number | null; nearestOtherGroup: string | null; simNearestOther: number | null; placedBy: string | null };
  namingReason?: string | null;
}
export interface TaxLevel {
  id: string;
  name: string;
  description: string | null;
  domainId?: string;
}
export interface TaxonomyModel {
  side: "skill" | "task";
  topics: TaxTopic[];
  groups: TaxLevel[];
  domains: TaxLevel[];
  requirementDomains: string[];
  note?: string;
}

export function familyCounts(w: WorkforceFile, side: "skill" | "task", id: string | number) {
  const idx = side === "skill" ? w.skillIds.indexOf(id as number) : w.taskIds.indexOf(id as string);
  if (idx < 0) return [];
  const m = side === "skill" ? w.skillPostingsByFamily : w.taskPostingsByFamily;
  return w.families
    .map((f, k) => ({ family: f.name, count: m[k]?.[idx] ?? 0 }))
    .filter((x) => x.count > 0)
    .sort((a, b) => b.count - a.count);
}

export function skillModel(
  s: SkillsFile,
  postings: PostingMeta[],
  rel: RelIndex,
  tasksById: Map<string, string>,
  stmts: z.infer<typeof SkillStatementsFile>,
  w: WorkforceFile,
): TaxonomyModel {
  const pc = new Map<number, number>();
  for (const p of postings) for (const t of new Set(p.skillTopics)) pc.set(t, (pc.get(t) ?? 0) + 1);
  const ex = new Map<number, { text: string; n: number }[]>();
  for (const st of decodeSkillStatements(stmts)) {
    if (st.topic < 0) continue;
    const arr = ex.get(st.topic) ?? [];
    arr.push({ text: st.text, n: st.nPostings });
    ex.set(st.topic, arr);
  }
  const reqDomains = new Set<string>();
  const all = new Map<string, boolean>();
  for (const t of s.topics) all.set(t.domainId, (all.get(t.domainId) ?? true) && t.isRequirement);
  for (const [k, v] of all) if (v) reqDomains.add(k);
  return {
    side: "skill",
    requirementDomains: [...reqDomains],
    note: s.unassigned.note,
    groups: s.groups.map((g) => ({ id: g.id, name: g.name, description: g.description, domainId: g.domainId })),
    domains: s.domains.map((d) => ({ id: d.id, name: d.name, description: d.description })),
    topics: s.topics.map((t) => ({
      key: `s${t.id}`,
      id: String(t.id),
      name: t.name,
      description: t.description,
      size: t.size,
      postings: pc.get(t.id) ?? 0,
      groupId: t.groupId,
      group: t.group,
      domainId: t.domainId,
      domain: t.domain,
      quality: t.quality,
      status: t.status,
      isRequirement: t.isRequirement,
      eligible: t.eligibleForInitiatives,
      refLabel: "ESCO",
      refCoverage: t.esco?.coverage07 ?? null,
      refNearest: t.esco?.nearest ?? [],
      examples: (ex.get(t.id) ?? []).sort((a, b) => b.n - a.n).slice(0, 6).map((x) => x.text),
      related: rel.topTasksForSkill(t.id, 5).map((p) => ({ id: p.taskId, name: tasksById.get(p.taskId) ?? p.taskId, affinity: p.affinity, shared: p.shared })),
      families: familyCounts(w, "skill", t.id).slice(0, 6),
      hierarchyFit: t.hierarchyFit,
      namingReason: t.namingReason,
    })),
  };
}

export function taskModel(t: TasksFile, rel: RelIndex, skillsById: Map<number, string>, w: WorkforceFile): TaxonomyModel {
  return {
    side: "task",
    requirementDomains: [],
    groups: t.groups.map((g) => ({ id: g.id, name: g.name, description: g.description, domainId: g.domainId })),
    domains: t.domains.map((d) => ({ id: d.id, name: d.name, description: d.description })),
    topics: t.topics.map((x) => ({
      key: x.id,
      id: x.id,
      name: x.name,
      description: x.description,
      size: x.size,
      postings: x.postings,
      groupId: x.groupId,
      group: x.group,
      domainId: x.domainId,
      domain: x.domain,
      quality: x.quality,
      status: x.status,
      isRequirement: false,
      eligible: true,
      refLabel: "O*NET",
      refCoverage: x.onet?.coverage07 ?? null,
      refNearest: x.onet?.nearest ?? [],
      examples: x.examples,
      related: rel.topSkillsForTask(x.id, 5).map((p) => ({ id: String(p.skillId), name: skillsById.get(p.skillId) ?? String(p.skillId), affinity: p.affinity, shared: p.shared })),
      families: (x.jobFamilies.length ? x.jobFamilies : familyCounts(w, "task", x.id)).slice(0, 6),
      hierarchyFit: x.hierarchyFit,
    })),
  };
}

import type { Level, SkillTopic, TaskTopic } from "@/schemas/snapshot";

export type Side = "skill" | "task";
export interface TopicLike {
  id: string | number;
  name: string;
  size: number;
  status: string;
  groupId: string;
  group: string;
  domainId: string;
  domain: string;
  description: string | null;
}
export interface TreeGroup<T extends TopicLike> {
  id: string;
  name: string;
  description: string | null;
  topics: T[];
  statements: number;
}
export interface TreeDomain<T extends TopicLike> {
  id: string;
  name: string;
  description: string | null;
  groups: TreeGroup<T>[];
  topics: number;
  statements: number;
  isRequirement: boolean;
}

/** Domain -> group -> topic tree, sorted by statement volume (largest first) for stable reading order. */
export function buildTree<T extends TopicLike>(
  topics: T[],
  groups: Level[],
  domains: Level[],
  isRequirement: (t: T) => boolean = () => false,
): TreeDomain<T>[] {
  const gDesc = new Map(groups.map((g) => [g.id, g.description]));
  const byDomain = new Map<string, TreeDomain<T>>();
  for (const d of domains)
    byDomain.set(d.id, { id: d.id, name: d.name, description: d.description, groups: [], topics: 0, statements: 0, isRequirement: false });
  const byGroup = new Map<string, TreeGroup<T>>();
  for (const t of topics) {
    let d = byDomain.get(t.domainId);
    if (!d) {
      d = { id: t.domainId, name: t.domain, description: null, groups: [], topics: 0, statements: 0, isRequirement: false };
      byDomain.set(t.domainId, d);
    }
    let g = byGroup.get(t.groupId);
    if (!g) {
      g = { id: t.groupId, name: t.group, description: gDesc.get(t.groupId) ?? null, topics: [], statements: 0 };
      byGroup.set(t.groupId, g);
      d.groups.push(g);
    }
    g.topics.push(t);
    g.statements += t.size;
    d.topics += 1;
    d.statements += t.size;
  }
  const out = [...byDomain.values()].filter((d) => d.topics > 0);
  for (const d of out) {
    d.isRequirement = d.groups.every((g) => g.topics.every(isRequirement));
    d.groups.sort((a, b) => b.statements - a.statements);
    for (const g of d.groups) g.topics.sort((a, b) => b.size - a.size);
  }
  return out.sort((a, b) => Number(a.isRequirement) - Number(b.isRequirement) || b.statements - a.statements);
}

export const skillTree = (f: { topics: SkillTopic[]; groups: Level[]; domains: Level[] }) =>
  buildTree(f.topics, f.groups, f.domains, (t) => t.isRequirement);
export const taskTree = (f: { topics: TaskTopic[]; groups: Level[]; domains: Level[] }) => buildTree(f.topics, f.groups, f.domains);

export function requirementDomainIds(topics: SkillTopic[]) {
  const all = new Map<string, boolean>();
  for (const t of topics) all.set(t.domainId, (all.get(t.domainId) ?? true) && t.isRequirement);
  return new Set([...all].filter(([, v]) => v).map(([k]) => k));
}

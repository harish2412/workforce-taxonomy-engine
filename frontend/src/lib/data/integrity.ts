import type { SnapshotData } from "./registry";

export interface IntegrityIssue {
  level: "error" | "warning";
  message: string;
}

/** Cross-file referential checks. Pure: used by the validator script, demo check and unit tests. */
export function checkIntegrity(d: {
  skills: SnapshotData<"skills">;
  tasks: SnapshotData<"tasks">;
  relationships: SnapshotData<"relationships">;
  skillStatements: SnapshotData<"skillStatements">;
  taskStatements: SnapshotData<"taskStatements">;
  postingsIndex: SnapshotData<"postingsIndex">;
  initiatives: SnapshotData<"initiatives">;
  manifest: SnapshotData<"manifest">;
}): IntegrityIssue[] {
  const out: IntegrityIssue[] = [];
  const skillIds = new Set(d.skills.topics.map((s) => s.id));
  const taskIds = new Set(d.tasks.topics.map((t) => t.id));
  const jobIds = new Set(d.postingsIndex.map((p) => p.jobId));
  const dup = <T,>(xs: T[]) => xs.length - new Set(xs).size;

  if (dup(d.skills.topics.map((s) => s.id))) out.push({ level: "error", message: "duplicate skill topic ids" });
  if (dup(d.tasks.topics.map((t) => t.id))) out.push({ level: "error", message: "duplicate task topic ids" });
  if (dup(d.postingsIndex.map((p) => p.jobId))) out.push({ level: "error", message: "duplicate posting ids" });

  const groupIds = new Set(d.skills.groups.map((g) => g.id));
  const domainIds = new Set(d.skills.domains.map((g) => g.id));
  for (const s of d.skills.topics) {
    if (!groupIds.has(s.groupId)) out.push({ level: "error", message: `skill ${s.id}: unknown group ${s.groupId}` });
    if (!domainIds.has(s.domainId)) out.push({ level: "error", message: `skill ${s.id}: unknown domain ${s.domainId}` });
  }
  const tGroupIds = new Set(d.tasks.groups.map((g) => g.id));
  for (const t of d.tasks.topics)
    if (!tGroupIds.has(t.groupId)) out.push({ level: "error", message: `task ${t.id}: unknown group ${t.groupId}` });

  for (const id of d.relationships.taskIds)
    if (!taskIds.has(id)) out.push({ level: "error", message: `relationship task ${id} not in taxonomy` });
  for (const id of d.relationships.skillIds)
    if (!skillIds.has(id)) out.push({ level: "error", message: `relationship skill ${id} not in taxonomy` });

  let unassigned = 0;
  const sizes = new Map<number, number>();
  for (const r of d.skillStatements.rows) {
    if (r[2] < 0) unassigned++;
    else if (!skillIds.has(r[2])) out.push({ level: "error", message: `statement ${r[0]} -> unknown topic ${r[2]}` });
    else sizes.set(r[2], (sizes.get(r[2]) ?? 0) + 1);
  }
  for (const s of d.skills.topics)
    if ((sizes.get(s.id) ?? 0) !== s.size)
      out.push({ level: "error", message: `skill ${s.id}: size ${s.size} != ${sizes.get(s.id) ?? 0} statements` });
  if (unassigned !== d.skills.unassigned.count)
    out.push({ level: "error", message: `unassigned statements ${unassigned} != ${d.skills.unassigned.count}` });

  const tSizes = new Map<string, number>();
  for (const r of d.taskStatements.rows) {
    if (!taskIds.has(r[1])) out.push({ level: "error", message: `task statement ${r[0]} -> unknown task ${r[1]}` });
    if (!jobIds.has(r[4])) out.push({ level: "error", message: `task statement ${r[0]} -> unknown posting ${r[4]}` });
    tSizes.set(r[1], (tSizes.get(r[1]) ?? 0) + 1);
  }
  for (const t of d.tasks.topics)
    if ((tSizes.get(t.id) ?? 0) !== t.size)
      out.push({ level: "error", message: `task ${t.id}: size ${t.size} != ${tSizes.get(t.id) ?? 0} statements` });

  for (const p of d.postingsIndex) {
    for (const s of p.skillTopics) if (!skillIds.has(s)) out.push({ level: "error", message: `posting ${p.jobId}: skill ${s}` });
    for (const t of p.taskTopics) if (!taskIds.has(t)) out.push({ level: "error", message: `posting ${p.jobId}: task ${t}` });
  }
  for (const i of d.initiatives.initiatives) {
    for (const r of [...(i.evaluation?.topTasks ?? []), ...(i.expected?.tasks ?? [])])
      if (r.id === null || !taskIds.has(String(r.id))) out.push({ level: "error", message: `initiative ${i.id}: task "${r.name}" unresolved` });
    for (const r of [...(i.evaluation?.topSkills ?? []), ...(i.expected?.skills ?? [])])
      if (r.id === null || !skillIds.has(Number(r.id))) out.push({ level: "error", message: `initiative ${i.id}: skill "${r.name}" unresolved` });
  }
  const c = d.manifest.counts;
  const expect: [string, number][] = [
    ["skillTopics", d.skills.topics.length],
    ["taskTopics", d.tasks.topics.length],
    ["postings", d.postingsIndex.length],
    ["uniqueSkillStatements", d.skillStatements.rows.length],
    ["taskStatements", d.taskStatements.rows.length],
    ["taskSkillPairs", d.relationships.taskIds.length * d.relationships.skillIds.length],
  ];
  for (const [k, v] of expect)
    if (c[k] !== v) out.push({ level: "error", message: `manifest count ${k}=${c[k]} but data has ${v}` });
  for (const w of d.manifest.warnings) out.push({ level: "warning", message: `generator: ${w}` });
  if (!d.initiatives.fullPlansAvailable)
    out.push({ level: "warning", message: "complete initiative plans are not in the snapshot (integration pending)" });
  return out;
}

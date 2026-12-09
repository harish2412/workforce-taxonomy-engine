import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { TopicDetail } from "@/components/taxonomy/topic-detail";
import { getRelIndex, getTaskModel } from "@/lib/data/models";
import { loadSnapshot } from "@/lib/data/server";
import { decodeTaskStatements } from "@/lib/data/decode";
import { fmt } from "@/lib/utils";

export const dynamicParams = false;
export async function generateStaticParams() {
  const t = await loadSnapshot("tasks");
  return t.topics.map((x) => ({ id: x.id }));
}
export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const t = await loadSnapshot("tasks");
  return { title: t.topics.find((x) => x.id === id)?.name ?? "Task topic" };
}

export default async function TaskTopicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [model, skills, tasks, ts, postings, rel] = await Promise.all([
    getTaskModel(),
    loadSnapshot("skills"),
    loadSnapshot("tasks"),
    loadSnapshot("taskStatements"),
    loadSnapshot("postingsIndex"),
    getRelIndex(),
  ]);
  const topic = model.topics.find((t) => t.id === id);
  const raw = tasks.topics.find((t) => t.id === id);
  if (!topic || !raw) notFound();
  const sName = new Map(skills.topics.map((t) => [t.id, t.name]));
  const pTitle = new Map(postings.map((p) => [p.jobId, p]));
  const rows = decodeTaskStatements(ts).filter((s) => s.taskId === id);
  const statements = rows.map((s) => ({ id: s.id, text: s.text, quote: s.quote, jobId: s.jobId, postingTitle: pTitle.get(s.jobId)?.title, grounding: s.grounding }));
  const linked = rel.topSkillsForTask(id, 12).map((p) => ({ ...p, name: sName.get(p.skillId) ?? String(p.skillId) }));
  const per = new Map<number, number>();
  for (const r of rows) per.set(r.jobId, (per.get(r.jobId) ?? 0) + 1);
  const ps = [...per.entries()]
    .map(([jobId, n]) => ({ jobId, n, title: pTitle.get(jobId)?.title ?? String(jobId), family: pTitle.get(jobId)?.family ?? "" }))
    .sort((a, b) => b.n - a.n)
    .slice(0, 12);
  const o = raw.onet;
  return (
    <TopicDetail
      side="task"
      topic={topic}
      isReqDomain={false}
      statements={statements}
      linked={linked}
      postings={ps}
      reference={{
        label: "O*NET",
        rows: [
          { k: "Coverage (cos ≥ 0.7)", v: fmt.pct(o?.coverage07) },
          { k: "Mean best similarity", v: fmt.score(o?.meanSimilarity) },
          { k: "Centroid → nearest DWA", v: fmt.score(o?.centroidNearestSim) },
          { k: "Top GWA", v: o?.topGwa ?? "—" },
          { k: "Top GWA share", v: fmt.pct(o?.topGwaShare) },
        ],
        nearest: o?.nearest ?? [],
      }}
      sources={["data/own_tasks/task_statements.csv", "data/own_tasks/task_taxonomy.csv", "outputs/own_tasks/task_onet_coverage.csv", "outputs/own_tasks/task_skill_mapping.csv"]}
    />
  );
}

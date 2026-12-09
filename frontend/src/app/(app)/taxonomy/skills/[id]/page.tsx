import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { TopicDetail } from "@/components/taxonomy/topic-detail";
import { getRelIndex, getSkillModel } from "@/lib/data/models";
import { loadSnapshot } from "@/lib/data/server";
import { decodeSkillStatements } from "@/lib/data/decode";
import { fmt } from "@/lib/utils";

export const dynamicParams = false;
export async function generateStaticParams() {
  const s = await loadSnapshot("skills");
  return s.topics.map((t) => ({ id: String(t.id) }));
}
export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const s = await loadSnapshot("skills");
  return { title: s.topics.find((t) => String(t.id) === id)?.name ?? "Skill topic" };
}

export default async function SkillTopicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [model, skills, tasks, st, postings, rel] = await Promise.all([
    getSkillModel(),
    loadSnapshot("skills"),
    loadSnapshot("tasks"),
    loadSnapshot("skillStatements"),
    loadSnapshot("postingsIndex"),
    getRelIndex(),
  ]);
  const topic = model.topics.find((t) => t.id === id);
  const raw = skills.topics.find((t) => String(t.id) === id);
  if (!topic || !raw) notFound();
  const tName = new Map(tasks.topics.map((t) => [t.id, t.name]));
  const statements = decodeSkillStatements(st)
    .filter((s) => s.topic === raw.id)
    .sort((a, b) => b.nPostings - a.nPostings || b.nMentions - a.nMentions)
    .map((s) => ({ id: s.id, text: s.text, nPostings: s.nPostings, nMentions: s.nMentions, category: s.category, level: s.level }));
  const linked = rel.topTasksForSkill(raw.id, 12).map((p) => ({ ...p, name: tName.get(p.taskId) ?? p.taskId }));
  const ps = postings
    .map((p) => ({ jobId: p.jobId, title: p.title, family: p.family, n: p.skillTopics.filter((x) => x === raw.id).length }))
    .filter((p) => p.n > 0)
    .sort((a, b) => b.n - a.n)
    .slice(0, 12);
  const e = raw.esco;
  return (
    <TopicDetail
      side="skill"
      topic={topic}
      isReqDomain={model.requirementDomains.includes(topic.domainId)}
      statements={statements}
      linked={linked}
      postings={ps}
      reference={{
        label: "ESCO",
        rows: [
          { k: "Coverage (cos ≥ 0.7)", v: fmt.pct(e?.coverage07) },
          { k: "Mean best similarity", v: fmt.score(e?.meanSimilarity) },
          { k: "Purity, ESCO level 1", v: fmt.pct(e?.purityL1) },
          { k: "Purity, ESCO level 2", v: fmt.pct(e?.purityL2) },
          { k: "Top ESCO level-1 group", v: e?.topGroupL1 ?? "—" },
        ],
        nearest: e?.nearest ?? [],
      }}
      sources={["data/processed/gemini_unique_statements.csv", "outputs/skill_leiden/skill_taxonomy.csv", "outputs/skill_leiden/esco_eval_leiden.csv", "outputs/own_tasks/task_skill_mapping.csv"]}
    />
  );
}

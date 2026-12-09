import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { ChartScatter, GitFork, Users } from "lucide-react";
import { Disclosure, Page, PageHeader, Provenance, Stat } from "@/components/common/page";
import { Skeleton } from "@/components/ui/misc";
import { SemanticExplorer } from "@/components/explorer/semantic-explorer";
import { RelationshipExplorer } from "@/components/relationships/explorer";
import { FamilyHeatmap, WorkforceView } from "@/components/workforce/workforce-view";
import { ByFamily, Confusion, Mobility, ModelComparison, Signals } from "@/components/seniority/seniority-view";
import { loadSnapshot } from "@/lib/data/server";
import { cn, fmt } from "@/lib/utils";

export const metadata: Metadata = { title: "Insights" };

const TABS = [
  { id: "semantic", label: "Semantic Map", icon: ChartScatter, lead: "Every extracted statement, placed by meaning. Statements the model embeds similarly sit together; colour shows the domain the taxonomy assigned." },
  { id: "relationships", label: "Relationships", icon: GitFork, lead: "How task topics connect to skill topics, by closeness of meaning and by how often they appear in the same posting." },
  { id: "workforce", label: "Workforce", icon: Users, lead: "Which skills and duties each job family asks for, and which are distinctive to it." },
] as const;
type Tab = (typeof TABS)[number]["id"];

export default async function InsightsPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const sp = await searchParams;
  const tab: Tab = TABS.some((t) => t.id === sp.tab) ? (sp.tab as Tab) : "semantic";
  const meta = TABS.find((t) => t.id === tab)!;
  const keep = (id: Tab) => (id === "semantic" ? "/insights" : `/insights?tab=${id}`);

  return (
    <Page wide>
      <PageHeader className="mb-7" title="Insights" description={meta.lead} actions={
      <nav aria-label="Insight views" className="max-w-full overflow-x-auto">
        <ul className="inline-flex items-center gap-0.5 rounded-full border border-border bg-surface-2 p-1 backdrop-blur-md">
          {TABS.map((t) => (
            <li key={t.id}>
              <Link
                href={keep(t.id)}
                aria-current={t.id === tab ? "page" : undefined}
                scroll={false}
                className={cn(
                  "inline-flex h-9 items-center gap-2 rounded-full px-3.5 text-[14px] font-medium whitespace-nowrap sm:px-4.5 transition-[background,color,box-shadow] duration-200",
                  t.id === tab ? "bg-raised text-fg shadow-[0_1px_2px_rgb(0_0_0/0.12),0_4px_12px_-6px_rgb(0_0_0/0.25)]" : "text-muted hover:text-fg",
                )}
              >
                <t.icon className="hidden size-4 sm:block" /> {t.label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      } />
      {tab === "semantic" && <SemanticTab />}
      {tab === "relationships" && <RelationshipsTab />}
      {tab === "workforce" && <WorkforceTab openSeniority={sp.seniority === "1"} />}
    </Page>
  );
}

function SemanticTab() {
  return (
    <>
      <SemanticExplorer />
      <Provenance className="mt-6" sources={["data/processed/gemini_embeddings.npy", "data/processed/own_task_embeddings.npy", "frontend/public/data/projection_*.json"]} note="Only 2D/3D coordinates are shipped to the browser; full vectors never leave the server. Search here is lexical; new text cannot be embedded in the browser." />
    </>
  );
}

async function RelationshipsTab() {
  const [rel, skills, tasks] = await Promise.all([loadSnapshot("relationships"), loadSnapshot("skills"), loadSnapshot("tasks")]);
  const inRel = new Set(rel.skillIds);
  const sMeta = skills.topics.filter((s) => inRel.has(s.id)).map((s) => ({ id: String(s.id), name: s.name, groupId: s.groupId, group: s.group, domainId: s.domainId, domain: s.domain }));
  const tMeta = tasks.topics.map((t) => ({ id: t.id, name: t.name, groupId: t.groupId, group: t.group, domainId: t.domainId, domain: t.domain }));
  return (
    <>
      <Suspense fallback={<Skeleton className="h-[600px] rounded-[22px]" />}>
        <RelationshipExplorer rel={rel} tasks={tMeta} skills={sMeta} />
      </Suspense>
      <Provenance className="mt-6" sources={[rel.source, "outputs/cooccurrence/own_task_skill_cooccurrence.npz", "config.yaml"]} note={`${rel.taskIds.length} tasks × ${rel.skillIds.length} skills = ${fmt.int(rel.taskIds.length * rel.skillIds.length)} pairs; requirement topics (2) are excluded.`} />
    </>
  );
}

async function WorkforceTab({ openSeniority }: { openSeniority: boolean }) {
  const [w, s, t, sen] = await Promise.all([loadSnapshot("workforce"), loadSnapshot("skills"), loadSnapshot("tasks"), loadSnapshot("seniority")]);
  const sizes = w.families.map((f) => f.postings);
  const skills = Object.fromEntries(s.topics.map((x) => [String(x.id), { name: x.name, group: x.group, domainId: x.domainId }]));
  const tasks = Object.fromEntries(t.topics.map((x) => [x.id, { name: x.name, group: x.group, domainId: x.domainId }]));
  const js = sen.summary.find((r) => r.model === "Skills only (Junior vs Senior)");
  const three = sen.summary.find((r) => r.model === "Skills only (3 bands)");
  const title = sen.summary.find((r) => r.model === "Title keywords (3 bands)");
  const maj = sen.summary.find((r) => r.model === "Majority class (3 bands)");
  return (
    <div className="space-y-4">
      <WorkforceView w={w} skills={skills} tasks={tasks} />
      <p className="max-w-4xl text-xs leading-relaxed text-faint">
        {w.note} The sample is stratified: each family holds {Math.min(...sizes)}–{Math.max(...sizes)} postings, so shares describe this sample of public postings, not the labour market or the relative size of families.
      </p>
      <Disclosure title="Skill demand across all families" hint="A heatmap of the most widespread skill topics in every job family">
        <FamilyHeatmap w={w} skills={skills} />
      </Disclosure>
      <Disclosure id="seniority" defaultOpen={openSeniority} title="Seniority and mobility" hint={`Do skills reveal how senior a role is? Junior vs senior from skills alone: ${fmt.pct(js?.accuracy)} accuracy`}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Junior vs senior, skills only" value={fmt.pct(js?.accuracy)} sub={`n = ${js?.postings} · macro F1 ${fmt.score(js?.macro_f1, 2)}`} accent="var(--skill)" />
          <Stat label="Three bands, skills only" value={fmt.pct(three?.accuracy)} sub={`majority baseline ${fmt.pct(maj?.accuracy)}`} />
          <Stat label="Three bands, title keywords" value={fmt.pct(title?.accuracy)} sub="titles carry level words (Director, Intern…)" />
          <Stat label="Mobility comparisons" value={fmt.int(sen.mobility.length)} sub="family × skill junior→senior gaps" />
        </div>
        <p className="text-xs text-muted">{sen.predictionCounts.withBand} postings state a seniority band; {sen.predictionCounts.crossValidated} received cross-validated predictions. Junior→senior comparisons rest on 5–6 postings per side: read them as directional.</p>
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
          <ModelComparison s={sen} />
          <Confusion s={sen} />
        </div>
        <div className="grid gap-4 xl:grid-cols-2">
          <Mobility s={sen} />
          <Signals s={sen} />
        </div>
        <ByFamily s={sen} />
        <Provenance sources={["outputs/seniority/summary.csv", "outputs/seniority/confusion.csv", "outputs/seniority/by_family.csv", "outputs/seniority/topic_signals.csv", "outputs/seniority/mobility_by_family.csv", "outputs/seniority/predictions.csv"]} />
      </Disclosure>
      <Provenance sources={["data/raw/sample_postings.csv", "data/processed/gemini_statement_postings.csv", "data/own_tasks/task_statements.csv"]} />
    </div>
  );
}

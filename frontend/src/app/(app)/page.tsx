import Link from "next/link";
import type { Metadata } from "next";
import { ArrowRight, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TaxonomyNetwork } from "@/components/home/taxonomy-network";
import { Pipeline, type Stage } from "@/components/home/pipeline";
import { LogoMark } from "@/components/shell/logo";
import { loadSnapshot } from "@/lib/data/server";
import { skillTree } from "@/lib/hierarchy";
import { fmt } from "@/lib/utils";

export const metadata: Metadata = { title: { absolute: "Workforce Taxonomy Engine" } };

export default async function HomePage() {
  const [m, skills, ev] = await Promise.all([loadSnapshot("manifest"), loadSnapshot("skills"), loadSnapshot("evaluation")]);
  const c = m.counts;
  const g = ev.grounding;
  const quotes = (g.taskStatements ?? 0) + (g.skillStatements ?? 0);
  const grounded = (g.taskExact ?? 0) + (g.skillVerbatim ?? 0);
  const tree = skillTree(skills);
  const net = tree.map((d) => ({
    id: d.id,
    name: d.name,
    statements: d.statements,
    topics: d.topics,
    req: d.isRequirement,
    groups: d.groups.map((x) => ({ id: x.id, name: x.name, statements: x.statements, topics: x.topics.map((t) => t.size) })),
  }));

  const stats = [
    { value: fmt.int(c.postings), label: "Job postings", sub: `across ${c.jobFamilies} job families` },
    { value: fmt.int(c.skillTopicsSkillKind), label: "Skill topics", sub: `in ${c.skillGroups} groups` },
    { value: fmt.int(c.taskTopics), label: "Task topics", sub: `in ${c.taskGroups} groups` },
    { value: fmt.pct0(quotes ? grounded / quotes : null), label: "Evidence grounded", sub: `${fmt.int(grounded)} of ${fmt.int(quotes)} quotes found verbatim` },
  ];

  const stages: Stage[] = [
    { id: "collect", title: "Collect", metric: `${fmt.int(c.postings)} postings`, detail: `Public job postings sampled evenly across ${c.jobFamilies} job families, with contact details masked.` },
    { id: "extract", title: "Extract", metric: `${fmt.int(c.skillMentions)} skill mentions · ${fmt.int(c.taskStatements)} duties`, detail: "Gemini reads every posting for skills and Claude for duties. Each statement keeps the exact quote it came from." },
    { id: "embed", title: "Embed", metric: `${fmt.int(c.embeddingDim)}-dimension vectors`, detail: `Qwen3-Embedding-8B places ${fmt.int(c.uniqueSkillStatements)} skill and ${fmt.int(c.taskStatements)} task statements in a shared space, so similar meanings sit close together.` },
    { id: "cluster", title: "Cluster", metric: `${c.skillTopicsSkillKind} skill topics · ${c.taskTopics} task topics`, detail: "Leiden community detection groups statements into topics, which are then named and arranged into groups and domains." },
    { id: "connect", title: "Connect", metric: `${fmt.int(c.taskSkillPairs)} task–skill links`, detail: "Tasks link to skills by meaning and by how often they appear together. An initiative is matched to the tasks it involves and the skills those tasks need." },
  ];

  return (
    <div className="mx-auto w-full max-w-[1280px] px-4 pt-28 pb-24 sm:px-8 lg:px-12">
      <section className="grid items-center gap-10 lg:min-h-[calc(100dvh-13rem)] lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-4">
        <div className="rise">
          <div className="glass inline-flex items-center gap-2 rounded-full py-1 pr-3.5 pl-1.5 text-[13px] font-medium text-fg-2">
            <LogoMark className="size-6" />
            Workforce Taxonomy Engine
          </div>
          <h1 className="mt-7 text-[46px] leading-[1.04] font-semibold tracking-[-0.045em] text-fg sm:text-[60px] xl:text-[68px] 2xl:text-[76px]">
            <span className="block whitespace-nowrap">Understand Work.</span>
            <span className="text-gradient block pb-1 whitespace-nowrap">Discover Skills.</span>
          </h1>
          <p className="mt-6 max-w-[50ch] text-[17px] leading-relaxed text-muted sm:text-[18px]">
            The engine reads {fmt.int(c.postings)} real job postings, pulls out every duty and skill with the quote behind it, and organises them into one
            connected taxonomy. Describe an initiative and it shows the work involved and the skills that work needs.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Button asChild variant="primary" size="lg">
              <Link href="/taxonomy">
                Explore taxonomy <ArrowRight />
              </Link>
            </Button>
            <Button asChild variant="secondary" size="lg">
              <Link href="/planner">
                <Sparkles /> Initiative Planner
              </Link>
            </Button>
          </div>
        </div>
        <div className="relative">
          <TaxonomyNetwork domains={net} />
        </div>
      </section>

      <section aria-label="Key figures" className="glass mt-6 grid grid-cols-2 rounded-[28px] lg:grid-cols-4">
        {stats.map((s, k) => (
          <div key={s.label} className={`px-7 py-7 ${k % 2 ? "border-l border-border" : ""} ${k >= 2 ? "border-t border-border lg:border-t-0" : ""} ${k === 2 ? "lg:border-l" : ""}`}>
            <div className="num text-[40px] leading-none font-semibold tracking-[-0.04em] text-fg">{s.value}</div>
            <div className="mt-3 text-[14px] font-medium text-fg-2">{s.label}</div>
            <div className="mt-0.5 text-[13px] text-faint">{s.sub}</div>
          </div>
        ))}
      </section>

      <section aria-labelledby="how" className="mt-24">
        <div className="mx-auto mb-12 max-w-2xl text-center">
          <h2 id="how" className="text-[32px] font-semibold tracking-[-0.03em] text-fg sm:text-[38px]">From postings to a skills plan</h2>
          <p className="mt-3 text-[16px] text-muted">Five stages, each recorded as an artifact you can trace.</p>
        </div>
        <div className="glass rounded-[28px] px-5 py-10 sm:px-12">
          <Pipeline stages={stages} />
        </div>
        <div className="mt-10 flex flex-wrap justify-center gap-x-6 gap-y-2 text-[14px]">
          <Link href="/evaluation" className="text-muted transition-colors hover:text-fg">See how well it works</Link>
          <Link href="/insights" className="text-muted transition-colors hover:text-fg">Explore the semantic map</Link>
          <Link href="/present" className="text-muted transition-colors hover:text-fg">Start the guided demo</Link>
        </div>
      </section>
    </div>
  );
}

import Link from "next/link";
import { ArrowLeft, ChevronRight } from "lucide-react";
import { Page, InfoTip, Provenance, Stat } from "@/components/common/page";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Badge, Dot } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Meter } from "@/components/ui/misc";
import { QualityBadge } from "./quality";
import { StatementList, type StatementRow } from "./statement-list";
import type { TaxTopic } from "@/lib/taxonomy-view";
import type { Pair } from "@/lib/relationships";
import { domainColor } from "@/lib/colors";
import { fmt } from "@/lib/utils";

export interface LinkedRow extends Pair {
  name: string;
}

export function TopicDetail({
  side,
  topic,
  isReqDomain,
  statements,
  linked,
  postings,
  reference,
  sources,
}: {
  side: "skill" | "task";
  topic: TaxTopic;
  isReqDomain: boolean;
  statements: StatementRow[];
  linked: LinkedRow[];
  postings: { jobId: number; title: string; family: string; n: number }[];
  reference: { label: string; rows: { k: string; v: string }[]; nearest: string[] };
  sources: string[];
}) {
  const color = domainColor(topic.domainId, isReqDomain);
  const base = side === "skill" ? "/taxonomy?side=skills" : "/taxonomy?side=tasks";
  const other = side === "skill" ? "/taxonomy/tasks" : "/taxonomy/skills";
  const maxFam = Math.max(1, ...topic.families.map((f) => f.count));
  const hf = topic.hierarchyFit;
  return (
    <Page wide>
      <div className="mb-4 flex flex-wrap items-center gap-1.5 text-xs text-muted">
        <Button asChild variant="ghost" size="sm" className="-ml-2"><Link href={base}><ArrowLeft /> Taxonomy Explorer</Link></Button>
        <span className="text-faint">/</span>
        <Link href={`${base}&domain=${topic.domainId}`} className="inline-flex items-center gap-1.5 hover:text-fg"><Dot color={color} />{topic.domain}</Link>
        <ChevronRight className="size-3 text-faint" />
        <Link href={`${base}&group=${topic.groupId}`} className="hover:text-fg">{topic.group}</Link>
      </div>
      <div className="mb-6 max-w-4xl">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={side} className="num">{side === "skill" ? `skill #${topic.id}` : topic.id}</Badge>
          <QualityBadge quality={topic.quality} />
          {topic.isRequirement && <Badge tone="outline">Requirement · excluded from initiative plans</Badge>}
        </div>
        <h1 className="mt-3 text-[34px] leading-[1.1] font-semibold tracking-[-0.03em] text-fg">{topic.name}</h1>
        {topic.description && <p className="mt-3 max-w-[68ch] text-[16px] leading-relaxed text-muted">{topic.description}</p>}
        {topic.namingReason && <p className="mt-2 text-xs leading-relaxed text-faint"><span className="font-medium text-muted">Review note.</span> {topic.namingReason}</p>}
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Statements" value={fmt.int(topic.size)} accent={color} />
        <Stat label="Postings" value={fmt.int(topic.postings)} sub="of 400 contain this topic" />
        <Stat label={`${reference.label} coverage ≥ 0.7`} value={fmt.pct(topic.refCoverage)} sub={`share of statements with a close ${reference.label} neighbour`} />
        <Stat
          label="Hierarchy fit"
          value={fmt.score(hf.simOwnGroup)}
          sub={hf.nearestOtherGroup ? `next: ${hf.nearestOtherGroup} (${fmt.score(hf.simNearestOther)})` : undefined}
          info="Cosine similarity of the topic centroid to its own group vs. the nearest other group."
        />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
        <Card className="overflow-hidden">
          <CardHeader title={`All ${fmt.int(statements.length)} statements`} description={side === "task" ? "Each duty with its verbatim evidence quote and source posting." : "Unique statements, with how many postings mention each."} />
          <StatementList rows={statements} side={side} />
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader
              title={`Linked ${side === "skill" ? "tasks" : "skills"}`}
              description="Top pairs by final affinity"
              actions={<InfoTip>Affinity = (1 − w)·semantic + w·co-occurrence rescaled onto the semantic range, w = 0.5. Shared = postings containing both topics.</InfoTip>}
            />
            {linked.length ? (
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-2xs text-faint">
                    <th className="px-4 py-2 text-left font-semibold">{side === "skill" ? "Task" : "Skill"}</th>
                    <th className="px-2 py-2 text-right font-semibold">Sem.</th>
                    <th className="px-2 py-2 text-right font-semibold">Co-oc.</th>
                    <th className="px-2 py-2 text-right font-semibold">Shared</th>
                    <th className="px-4 py-2 text-right font-semibold">Affinity</th>
                  </tr>
                </thead>
                <tbody>
                  {linked.map((r) => (
                    <tr key={`${r.taskId}-${r.skillId}`} className="border-t border-border">
                      <td className="max-w-0 px-4 py-1.5"><Link className="block truncate text-fg-2 hover:text-accent" href={`${other}/${side === "skill" ? r.taskId : r.skillId}`}>{r.name}</Link></td>
                      <td className="num px-2 py-1.5 text-right text-muted">{fmt.score(r.semantic)}</td>
                      <td className="num px-2 py-1.5 text-right text-muted">{fmt.score(r.cooccurrence)}</td>
                      <td className="num px-2 py-1.5 text-right text-muted">{r.shared}</td>
                      <td className="num px-4 py-1.5 text-right text-fg">{fmt.score(r.affinity)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <CardBody className="text-xs text-muted">Requirement topics are not part of the task–skill mapping.</CardBody>
            )}
            <div className="border-t border-border px-4 py-2">
              <Link href={`/insights?tab=relationships&${side}=${topic.id}`} className="text-xs text-accent hover:underline">Open in relationship explorer →</Link>
            </div>
          </Card>
          <Card>
            <CardHeader title="Job families" description="Postings containing this topic, by family" />
            <CardBody className="space-y-1.5">
              {topic.families.map((f) => (
                <div key={f.family} className="grid grid-cols-[1fr_110px_32px] items-center gap-2 text-xs">
                  <span className="truncate text-fg-2">{f.family}</span>
                  <Meter value={f.count} max={maxFam} color={side === "skill" ? "var(--skill)" : "var(--task)"} label={f.family} />
                  <span className="num text-right text-muted">{f.count}</span>
                </div>
              ))}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title={`${reference.label} alignment`} />
            <CardBody className="space-y-3 text-xs">
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5">
                {reference.rows.map((r) => (
                  <div key={r.k} className="contents">
                    <dt className="text-muted">{r.k}</dt>
                    <dd className="num text-right text-fg-2">{r.v}</dd>
                  </div>
                ))}
              </dl>
              {reference.nearest.length > 0 && (
                <div>
                  <div className="mb-1 text-2xs font-semibold text-faint">Nearest concepts</div>
                  <ul className="space-y-1 text-fg-2">
                    {reference.nearest.map((n) => <li key={n} className="leading-snug">· {n}</li>)}
                  </ul>
                </div>
              )}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Postings" description={`Top ${postings.length} by statements from this topic`} />
            <ul className="divide-y divide-border">
              {postings.map((p) => (
                <li key={p.jobId}>
                  <Link href={`/postings/${p.jobId}`} className="flex items-center gap-2 px-4 py-2 text-xs hover:bg-surface-2">
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-fg-2">{p.title}</span>
                      <span className="block truncate text-2xs text-faint">{p.family}</span>
                    </span>
                    <span className="num text-muted">{p.n}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
      <Provenance className="mt-6" sources={sources} />
    </Page>
  );
}

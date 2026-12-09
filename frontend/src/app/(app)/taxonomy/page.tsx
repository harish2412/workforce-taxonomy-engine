import type { Metadata } from "next";
import { Suspense } from "react";
import { Page, PageHeader, Provenance } from "@/components/common/page";
import { Skeleton } from "@/components/ui/misc";
import { TaxonomyExplorer } from "@/components/taxonomy/explorer";
import { getSkillModel, getTaskModel } from "@/lib/data/models";
import { loadSnapshot } from "@/lib/data/server";
import { fmt } from "@/lib/utils";

export const metadata: Metadata = { title: "Taxonomy Explorer" };

export default async function TaxonomyPage() {
  const [skill, task, m] = await Promise.all([getSkillModel(), getTaskModel(), loadSnapshot("manifest")]);
  const c = m.counts;
  return (
    <Page wide>
      <PageHeader
        className="mb-7"
        title="Taxonomy Explorer"
        description={`Every skill and duty found in ${fmt.int(c.postings)} postings, grouped by meaning into topics, groups and domains. Select any part of the hierarchy to go deeper.`}
      />
      <Suspense fallback={<Skeleton className="h-[680px] rounded-[22px]" />}>
        <TaxonomyExplorer models={{ skill, task }} />
      </Suspense>
      <Provenance
        className="mt-8"
        sources={["outputs/skill_leiden/skill_taxonomy.csv", "outputs/skill_leiden/skill_hierarchy.csv", "outputs/skill_leiden/esco_eval_leiden.csv", "data/own_tasks/task_taxonomy.csv", "outputs/own_tasks/task_hierarchy.csv", "outputs/own_tasks/task_onet_coverage.csv", "outputs/own_tasks/task_skill_mapping.csv"]}
      />
    </Page>
  );
}

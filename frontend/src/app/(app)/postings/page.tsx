import type { Metadata } from "next";
import { FileText, PlugZap } from "lucide-react";
import { Page, PageHeader, Provenance } from "@/components/common/page";
import { Notice } from "@/components/common/states";
import { Badge } from "@/components/ui/badge";
import { PostingsIndexView } from "@/components/postings/postings-index";
import { loadSnapshot } from "@/lib/data/server";
import { fmt } from "@/lib/utils";

export const metadata: Metadata = { title: "Job Posting Analyzer" };

export default async function PostingsPage() {
  const [postings, m] = await Promise.all([loadSnapshot("postingsIndex"), loadSnapshot("manifest")]);
  return (
    <Page wide>
      <PageHeader
        eyebrow="Intelligence"
        title="Job posting analyzer"
        description="Open any of the 400 postings to see every extracted skill and duty highlighted in the original text, the topic each maps to, and the Rule + NLP baseline for comparison."
        meta={
          <>
            <Badge tone="neutral"><FileText /> {fmt.int(postings.length)} postings</Badge>
            <Badge tone="skill">{fmt.int(m.counts.skillMentions)} skill mentions</Badge>
            <Badge tone="task">{fmt.int(m.counts.taskStatements)} duties</Badge>
            <Badge tone="semantic">{fmt.int(m.counts.ruleNlpStatements)} Rule + NLP statements</Badge>
          </>
        }
      />
      <Notice tone="initiative" icon={<PlugZap />} title="Analysing a new posting is integration-pending" className="mb-4">
        Extraction ran offline (Gemini for skills, Claude for duties) and the existing API exposes no extraction endpoint, so new text cannot be
        analysed from this interface. Everything below is the recorded output for the committed corpus. {fmt.int(m.privacy.maskedSpans)} e-mail
        addresses and phone numbers in posting text are masked.
      </Notice>
      <PostingsIndexView postings={postings} />
      <Provenance className="mt-6" sources={["data/raw/sample_postings.csv", "data/processed/gemini_statement_postings.csv", "data/own_tasks/task_statements.csv", "data/extracted/skill_statements_sample.csv"]} />
    </Page>
  );
}

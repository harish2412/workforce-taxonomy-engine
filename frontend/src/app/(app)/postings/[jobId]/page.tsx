import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { Suspense } from "react";
import { ArrowLeft } from "lucide-react";
import { Page, Provenance } from "@/components/common/page";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/misc";
import { PostingView } from "@/components/postings/posting-view";
import { loadSnapshot } from "@/lib/data/server";
import { PostingDetail } from "@/schemas/snapshot";

export const dynamicParams = false;
export async function generateStaticParams() {
  const idx = await loadSnapshot("postingsIndex");
  return idx.map((p) => ({ jobId: String(p.jobId) }));
}
export async function generateMetadata({ params }: { params: Promise<{ jobId: string }> }): Promise<Metadata> {
  const { jobId } = await params;
  const idx = await loadSnapshot("postingsIndex");
  return { title: idx.find((p) => String(p.jobId) === jobId)?.title ?? "Posting" };
}

async function loadPosting(jobId: string) {
  if (!/^\d{1,20}$/.test(jobId)) return null;
  try {
    const raw = await readFile(path.join(process.cwd(), "public", "data", "postings", `${jobId}.json`), "utf8");
    const r = PostingDetail.safeParse(JSON.parse(raw));
    return r.success ? r.data : null;
  } catch {
    return null;
  }
}

export default async function PostingPage({ params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  const [p, skills, tasks] = await Promise.all([loadPosting(jobId), loadSnapshot("skills"), loadSnapshot("tasks")]);
  if (!p) notFound();
  const skillNames = Object.fromEntries(skills.topics.map((t) => [String(t.id), t.name]));
  const taskNames = Object.fromEntries(tasks.topics.map((t) => [t.id, t.name]));
  return (
    <Page wide className="pt-4">
      <Button asChild variant="ghost" size="sm" className="mb-3 -ml-2"><Link href="/postings"><ArrowLeft /> All postings</Link></Button>
      <Suspense fallback={<Skeleton className="h-[600px]" />}>
        <PostingView p={p} skillNames={skillNames} taskNames={taskNames} />
      </Suspense>
      <Provenance className="mt-6" sources={["data/raw/sample_postings.csv", "data/processed/gemini_statement_postings.csv", "data/own_tasks/task_statements.csv", "outputs/seniority/predictions.csv"]} note="Contact details masked" />
    </Page>
  );
}

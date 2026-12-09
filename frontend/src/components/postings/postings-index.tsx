"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import type { PostingMeta } from "@/schemas/snapshot";
import { DataTable } from "@/components/common/data-table";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SearchInput, Select } from "@/components/ui/input";
import { normalize } from "@/lib/search";
import { fmt } from "@/lib/utils";

const LEVEL_ORDER = ["Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive", "Not stated"];

export function PostingsIndexView({ postings }: { postings: PostingMeta[] }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [family, setFamily] = useState("");
  const [level, setLevel] = useState("");
  const families = useMemo(() => [...new Set(postings.map((p) => p.family))].sort(), [postings]);
  const rows = useMemo(() => {
    const n = normalize(q);
    return postings.filter(
      (p) => (!family || p.family === family) && (!level || p.experienceLevel === level) && (!n || normalize(`${p.title} ${p.company ?? ""} ${p.location ?? ""} ${p.jobId}`).includes(n)),
    );
  }, [postings, q, family, level]);
  const columns = useMemo<ColumnDef<PostingMeta, unknown>[]>(
    () => [
      {
        accessorKey: "title",
        header: "Posting",
        cell: (c) => (
          <Link href={`/postings/${c.row.original.jobId}`} className="block min-w-0" onClick={(e) => e.stopPropagation()}>
            <span className="block truncate font-medium text-fg hover:text-accent">{c.row.original.title}</span>
            <span className="block truncate text-2xs text-faint">{[c.row.original.company, c.row.original.location].filter(Boolean).join(" · ") || "—"}</span>
          </Link>
        ),
      },
      { accessorKey: "family", header: "Job family", cell: (c) => <span className="text-xs">{String(c.getValue())}</span> },
      { accessorKey: "experienceLevel", header: "Stated level", meta: { width: 130 }, cell: (c) => <span className="text-xs text-muted">{String(c.getValue())}</span>, sortingFn: (a, b) => LEVEL_ORDER.indexOf(a.original.experienceLevel) - LEVEL_ORDER.indexOf(b.original.experienceLevel) },
      { accessorKey: "nSkillMentions", header: "Skills", meta: { align: "right", width: 76 }, cell: (c) => <span className="num text-skill">{fmt.int(c.getValue())}</span> },
      { accessorKey: "nTasks", header: "Tasks", meta: { align: "right", width: 70 }, cell: (c) => <span className="num text-task">{fmt.int(c.getValue())}</span> },
      { accessorKey: "nRuleStatements", header: "Rule+NLP", meta: { align: "right", width: 90 }, cell: (c) => <span className="num text-muted">{fmt.int(c.getValue())}</span> },
      {
        id: "seniority",
        header: "Predicted",
        meta: { width: 110 },
        accessorFn: (p) => p.seniority?.predicted ?? "",
        cell: (c) => {
          const s = c.row.original.seniority;
          return s ? <Badge tone="neutral" title={`P(junior) ${fmt.pct0(s.pJunior)} · P(mid) ${fmt.pct0(s.pMid)} · P(senior) ${fmt.pct0(s.pSenior)}`}>{s.predicted}</Badge> : <span className="text-faint">—</span>;
        },
      },
    ],
    [],
  );
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2.5">
        <SearchInput value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title, organisation, location…" className="w-full sm:w-80" aria-label="Search postings" />
        <Select value={family} onChange={(e) => setFamily(e.target.value)} aria-label="Job family" className="w-auto">
          <option value="">All job families</option>
          {families.map((f) => <option key={f}>{f}</option>)}
        </Select>
        <Select value={level} onChange={(e) => setLevel(e.target.value)} aria-label="Stated level" className="w-auto">
          <option value="">Any stated level</option>
          {LEVEL_ORDER.map((l) => <option key={l}>{l}</option>)}
        </Select>
        <span className="num ml-auto text-xs text-muted">{rows.length} of {postings.length}</span>
      </div>
      <DataTable caption="Job postings" data={rows} columns={columns} getRowId={(p) => String(p.jobId)} onRowClick={(p) => router.push(`/postings/${p.jobId}`)} height="calc(100dvh - 17rem)" rowHeight={48} initialSort={[{ id: "nSkillMentions", desc: true }]} />
    </Card>
  );
}

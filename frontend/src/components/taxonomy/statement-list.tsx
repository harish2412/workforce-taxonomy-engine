"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { SearchInput } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { normalize } from "@/lib/search";
import { fmt } from "@/lib/utils";

export interface StatementRow {
  id: string;
  text: string;
  quote?: string;
  jobId?: number;
  postingTitle?: string;
  nPostings?: number;
  nMentions?: number;
  category?: string;
  level?: string;
  grounding?: string | null;
}

export function StatementList({ rows, side }: { rows: StatementRow[]; side: "skill" | "task" }) {
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(40);
  const f = useMemo(() => {
    const n = normalize(q);
    return n ? rows.filter((r) => normalize(`${r.text} ${r.quote ?? ""} ${r.postingTitle ?? ""}`).includes(n)) : rows;
  }, [rows, q]);
  return (
    <div>
      <div className="flex items-center gap-2 border-b border-border px-4 py-2.5">
        <SearchInput value={q} onChange={(e) => (setQ(e.target.value), setLimit(40))} placeholder="Filter statements…" className="w-64" aria-label="Filter statements" />
        <span className="num ml-auto text-xs text-muted">{f.length} of {rows.length}</span>
      </div>
      <ul className="divide-y divide-border">
        {f.slice(0, limit).map((r) => (
          <li key={r.id} className="px-4 py-2.5">
            <div className="flex items-start gap-3">
              <p className="min-w-0 flex-1 text-[13px] leading-relaxed text-fg-2">{r.text}</p>
              {side === "skill" ? (
                <span className="num shrink-0 text-2xs text-muted" title="Postings containing this statement · total mentions">
                  {fmt.int(r.nPostings)} post. · {fmt.int(r.nMentions)}×
                </span>
              ) : null}
            </div>
            {side === "skill" ? (
              <div className="mt-1 flex flex-wrap gap-1">
                {r.category && <Badge tone="neutral">{r.category}</Badge>}
                {r.level && r.level !== "unspecified" && <Badge tone="outline">{r.level}</Badge>}
              </div>
            ) : (
              <div className="mt-1.5 flex flex-wrap items-start gap-x-3 gap-y-1 text-xs">
                {r.quote && (
                  <blockquote className="min-w-0 flex-1 border-l-2 border-task/50 pl-2 text-muted italic">“{r.quote}”</blockquote>
                )}
                {r.jobId !== undefined && (
                  <Link href={`/postings/${r.jobId}?task=${encodeURIComponent(r.id)}`} className="shrink-0 text-2xs text-accent hover:underline">
                    {r.postingTitle ?? `posting ${r.jobId}`} →
                  </Link>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {f.length > limit && (
        <div className="border-t border-border p-2 text-center">
          <button className="text-xs text-accent hover:underline" onClick={() => setLimit((l) => l + 80)}>Show more ({f.length - limit} remaining)</button>
        </div>
      )}
    </div>
  );
}

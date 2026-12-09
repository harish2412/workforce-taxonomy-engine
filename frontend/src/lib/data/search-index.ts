import "server-only";
import { loadSnapshot } from "./server";
import type { SearchItem } from "@/lib/search";
import { NAV_ITEMS } from "@/components/shell/nav";

/** Built once on the server and served as a static JSON route; fetched by the command palette only when opened. */
export async function buildSearchIndex(): Promise<SearchItem[]> {
  const [skills, tasks, postings, inits] = await Promise.all([
    loadSnapshot("skills"),
    loadSnapshot("tasks"),
    loadSnapshot("postingsIndex"),
    loadSnapshot("initiatives"),
  ]);
  const items: SearchItem[] = NAV_ITEMS.map((n) => ({ id: `page:${n.href}`, type: "page", title: n.label, subtitle: n.description, href: n.href }));
  for (const d of skills.domains) items.push({ id: `sd:${d.id}`, type: "domain", title: d.name, subtitle: "Skill domain", href: `/taxonomy?side=skills&domain=${d.id}` });
  for (const g of skills.groups) items.push({ id: `sg:${g.id}`, type: "group", title: g.name, subtitle: `Skill group · ${g.domain ?? ""}`, href: `/taxonomy?side=skills&group=${g.id}` });
  for (const t of skills.topics)
    items.push({ id: `s:${t.id}`, type: "skill", title: t.name, subtitle: `${t.group} · ${t.size} statements`, href: `/taxonomy/skills/${t.id}`, keywords: `${t.group} ${t.domain} ${t.description ?? ""}`.slice(0, 300) });
  for (const d of tasks.domains) items.push({ id: `td:${d.id}`, type: "domain", title: d.name, subtitle: "Task domain", href: `/taxonomy?side=tasks&domain=${d.id}` });
  for (const g of tasks.groups) items.push({ id: `tg:${g.id}`, type: "group", title: g.name, subtitle: `Task group · ${g.domain ?? ""}`, href: `/taxonomy?side=tasks&group=${g.id}` });
  for (const t of tasks.topics)
    items.push({ id: `t:${t.id}`, type: "task", title: t.name, subtitle: `${t.id} · ${t.group}`, href: `/taxonomy/tasks/${t.id}`, keywords: `${t.id} ${t.group} ${t.domain} ${t.description ?? ""}`.slice(0, 300) });
  for (const p of postings)
    items.push({ id: `p:${p.jobId}`, type: "posting", title: p.title, subtitle: `${p.family} · ${p.experienceLevel}`, href: `/postings/${p.jobId}`, keywords: `${p.company ?? ""} ${p.family} ${p.jobId}` });
  for (const i of inits.initiatives)
    items.push({ id: `i:${i.id}`, type: "initiative", title: i.text, subtitle: `${i.source}${i.expectedStatus ? ` · expected ${i.expectedStatus.replace("_", " ")}` : ""}`, href: `/planner?example=${encodeURIComponent(i.id)}` });
  return items;
}

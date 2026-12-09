/** Lightweight lexical search (exact > prefix > word-prefix > substring > fuzzy subsequence). Not semantic. */
export interface SearchItem {
  id: string;
  type: "skill" | "task" | "domain" | "group" | "posting" | "initiative" | "page";
  title: string;
  subtitle?: string;
  href: string;
  keywords?: string;
}

export function normalize(s: string) {
  return s.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9*+#&/ .-]/g, " ").replace(/\s+/g, " ").trim();
}

export function score(query: string, target: string): number {
  const q = normalize(query);
  const t = normalize(target);
  if (!q) return 0;
  if (t === q) return 100;
  if (t.startsWith(q)) return 80;
  if (t.split(" ").some((w) => w.startsWith(q))) return 65;
  const idx = t.indexOf(q);
  if (idx >= 0) return 50 - Math.min(idx, 20) / 2;
  const words = q.split(" ");
  if (words.length > 1 && words.every((w) => t.includes(w))) return 40;
  // fuzzy subsequence, penalised by gaps
  let ti = 0,
    gaps = 0;
  for (const ch of q.replace(/ /g, "")) {
    const f = t.indexOf(ch, ti);
    if (f < 0) return 0;
    gaps += f - ti;
    ti = f + 1;
  }
  return Math.max(1, 25 - gaps / 2);
}

export function search(items: SearchItem[], query: string, limit = 40): SearchItem[] {
  if (!query.trim()) return [];
  return items
    .map((it) => ({ it, s: Math.max(score(query, it.title), score(query, it.keywords ?? "") * 0.7) }))
    .filter((x) => x.s >= 10)
    .sort((a, b) => b.s - a.s || a.it.title.localeCompare(b.it.title))
    .slice(0, limit)
    .map((x) => x.it);
}

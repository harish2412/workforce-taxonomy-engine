export interface Annotation {
  id: string;
  start: number;
  end: number;
  kind: string;
}
export interface Segment {
  text: string;
  start: number;
  annotations: Annotation[];
}

/**
 * Splits text into segments at every annotation boundary. Overlapping annotations are kept (a segment lists all
 * annotations covering it), so nothing is dropped or merged. Rendering is plain text inside <mark>, never HTML.
 */
export function segment(text: string, anns: Annotation[]): Segment[] {
  const valid = anns.filter((a) => a.start >= 0 && a.end > a.start && a.end <= text.length);
  const cuts = new Set<number>([0, text.length]);
  for (const a of valid) {
    cuts.add(a.start);
    cuts.add(a.end);
  }
  const points = [...cuts].sort((a, b) => a - b);
  const out: Segment[] = [];
  for (let k = 0; k < points.length - 1; k++) {
    const s = points[k]!,
      e = points[k + 1]!;
    if (e <= s) continue;
    out.push({ text: text.slice(s, e), start: s, annotations: valid.filter((a) => a.start <= s && a.end >= e) });
  }
  return out;
}

/** Case-insensitive find-in-document; returns [start, end) ranges. */
export function findAll(text: string, query: string, max = 500): [number, number][] {
  const q = query.trim().toLowerCase();
  if (q.length < 2) return [];
  const lower = text.toLowerCase();
  const out: [number, number][] = [];
  let i = lower.indexOf(q);
  while (i >= 0 && out.length < max) {
    out.push([i, i + q.length]);
    i = lower.indexOf(q, i + q.length);
  }
  return out;
}

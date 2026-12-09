import type { RelationshipsFile } from "@/schemas/snapshot";

export type RelMetric = "affinity" | "semantic" | "cooccurrence" | "shared";
export const REL_METRICS: Record<RelMetric, { label: string; short: string; explain: string; format: "score" | "int" }> = {
  affinity: {
    label: "Final affinity",
    short: "Affinity",
    explain:
      "The task–skill affinity the engine uses: (1 − w)·semantic + w·co-occurrence, where co-occurrence is first rescaled onto the semantic score's own range (w = 0.5 in config.yaml).",
    format: "score",
  },
  semantic: {
    label: "Semantic similarity",
    short: "Semantic",
    explain: "Cosine similarity between the task topic centroid and the skill topic centroid in Qwen3-Embedding-8B space.",
    format: "score",
  },
  cooccurrence: {
    label: "Co-occurrence (Jaccard)",
    short: "Co-occurrence",
    explain: "Jaccard overlap of the postings that contain the task topic and the postings that contain the skill topic.",
    format: "score",
  },
  shared: {
    label: "Shared postings",
    short: "Shared",
    explain: "Number of the 400 postings that contain at least one statement of both topics.",
    format: "int",
  },
};

export interface Pair {
  taskId: string;
  skillId: number;
  ti: number;
  sj: number;
  affinity: number;
  semantic: number;
  cooccurrence: number;
  shared: number;
  rank: number;
}

export class RelIndex {
  readonly ti: Map<string, number>;
  readonly sj: Map<number, number>;
  constructor(readonly r: RelationshipsFile) {
    this.ti = new Map(r.taskIds.map((t, i) => [t, i]));
    this.sj = new Map(r.skillIds.map((s, j) => [s, j]));
  }
  pair(taskId: string, skillId: number): Pair | null {
    const i = this.ti.get(taskId);
    const j = this.sj.get(skillId);
    if (i === undefined || j === undefined) return null;
    return this.at(i, j);
  }
  at(i: number, j: number): Pair {
    const r = this.r;
    return {
      taskId: r.taskIds[i]!,
      skillId: r.skillIds[j]!,
      ti: i,
      sj: j,
      affinity: r.affinity[i]![j]!,
      semantic: r.semantic[i]![j]!,
      cooccurrence: r.cooccurrence[i]![j]!,
      shared: r.shared[i]![j]!,
      rank: r.rank[i]![j]!,
    };
  }
  value(i: number, j: number, m: RelMetric) {
    return this.r[m][i]![j]!;
  }
  /** Top-N skills for a task by the chosen metric, optionally above a floor. */
  topSkillsForTask(taskId: string, n: number, m: RelMetric = "affinity", min = -Infinity, allow?: Set<number>): Pair[] {
    const i = this.ti.get(taskId);
    if (i === undefined) return [];
    const out: Pair[] = [];
    this.r.skillIds.forEach((s, j) => {
      if (allow && !allow.has(s)) return;
      if (this.value(i, j, m) >= min) out.push(this.at(i, j));
    });
    return out.sort((a, b) => b[m] - a[m]).slice(0, n);
  }
  topTasksForSkill(skillId: number, n: number, m: RelMetric = "affinity", min = -Infinity, allow?: Set<string>): Pair[] {
    const j = this.sj.get(skillId);
    if (j === undefined) return [];
    const out: Pair[] = [];
    this.r.taskIds.forEach((t, i) => {
      if (allow && !allow.has(t)) return;
      if (this.value(i, j, m) >= min) out.push(this.at(i, j));
    });
    return out.sort((a, b) => b[m] - a[m]).slice(0, n);
  }
  /** Strongest pairs overall (each task contributes its top-k), for Sankey / bipartite overviews. */
  strongest(opts: { perTask: number; metric: RelMetric; min?: number; tasks?: Set<string>; skills?: Set<number> }): Pair[] {
    const out: Pair[] = [];
    for (const t of this.r.taskIds) {
      if (opts.tasks && !opts.tasks.has(t)) continue;
      out.push(...this.topSkillsForTask(t, opts.perTask, opts.metric, opts.min ?? -Infinity, opts.skills));
    }
    return out;
  }
  range(m: RelMetric) {
    let lo = Infinity,
      hi = -Infinity;
    for (const row of this.r[m])
      for (const v of row) {
        lo = Math.min(lo, v);
        hi = Math.max(hi, v);
      }
    return [lo, hi] as const;
  }
}

import type { InitiativeExample } from "@/schemas/snapshot";

export interface PlannerRef {
  tasks: Record<string, { name: string; group: string; domainId: string }>;
  skills: Record<string, { name: string; group: string; domainId: string; eligible: boolean }>;
  /** Up to two corpus statements per task topic (illustrative evidence, not engine-selected). */
  taskEvidence: Record<string, { text: string; quote: string; jobId: number; title: string }[]>;
  /** Genuine mapping affinities between the tasks and skills each example returned (task_skill_mapping.csv). */
  edges: Record<string, { taskId: string; skillId: number; affinity: number }[]>;
  threshold: number;
  scopeRule: string;
  activeConfig: { alpha: number; coocWeight: number; llmDecomposition: boolean };
  goldHeadline: { taskHit3: number | null; skillHit3: number | null };
}
export type Example = InitiativeExample;

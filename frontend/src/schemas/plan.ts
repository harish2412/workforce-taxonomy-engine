/**
 * Canonical initiative-plan contract used by every planner view. Two genuine upstream shapes are normalised into
 * it: the live FastAPI response (src/api.py POST /plan) and a Supabase `initiatives` row
 * (src/export_supabase.py dump()). Field names differ between them (tasks[].id vs tasks[].task_id, no `rank` in
 * /plan, `group`/`domain` only in /plan) — see docs/BACKEND_INTEGRATION.md. Missing fields stay null; nothing is
 * filled in or estimated.
 */
import { z } from "zod";

const n = z.number().nullable().optional();
const s = z.string().nullable().optional();

/** Evidence items as produced by InitiativeEngine._task_evidence / _skill_evidence (keys vary by side). */
export const UpstreamEvidence = z
  .object({
    text: s,
    quote: s,
    posting_title: s,
    agency: s,
    job_family: s,
    posting_id: z.union([z.string(), z.number()]).nullable().optional(),
    statement_id: s,
    grounded: z.boolean().nullable().optional(),
    n_postings: n,
  })
  .loose();

const Seniority = z.record(z.string(), z.number()).nullable().optional();
const Status = z.enum(["supported", "partial", "out_of_scope"]);

export const LivePlanResponse = z.object({
  id: z.null().optional(),
  initiative: z.string(),
  source: z.string(),
  status: Status,
  weak_match: z.boolean(),
  top_task_score: z.number(),
  phrases: z.array(z.string()),
  tasks: z.array(z.object({ id: z.string(), name: z.string(), score: z.number(), evidence: z.array(UpstreamEvidence) })),
  skills: z.array(
    z.object({
      id: z.number(),
      name: z.string(),
      score: z.number(),
      direct: z.number(),
      via_tasks: z.number(),
      linked_task: z.string().nullable(),
      group: z.string().nullable().optional(),
      domain: z.string().nullable().optional(),
      evidence: z.array(UpstreamEvidence),
    }),
  ),
  seniority: Seniority,
});
export type LivePlanResponse = z.infer<typeof LivePlanResponse>;

export const SupabaseInitiativeRow = z.object({
  id: z.string(),
  initiative: z.string(),
  source: z.string(),
  status: Status,
  weak_match: z.boolean(),
  top_task_score: z.number(),
  phrases: z.array(z.string()).nullable(),
  tasks: z.array(
    z.object({ rank: z.number(), task_id: z.string(), name: z.string(), score: z.number(), evidence: z.array(UpstreamEvidence) }),
  ),
  skills: z.array(
    z.object({
      rank: z.number(),
      skill_id: z.number(),
      name: z.string(),
      score: z.number(),
      direct: z.number(),
      via_tasks: z.number(),
      linked_task: z.string().nullable(),
      evidence: z.array(UpstreamEvidence),
    }),
  ),
  seniority: Seniority,
  expected_status: z.string().nullable().optional(),
});
export type SupabaseInitiativeRow = z.infer<typeof SupabaseInitiativeRow>;

export const LiveHealth = z.object({
  ok: z.boolean(),
  gpu: z.boolean(),
  tasks: z.number(),
  skills: z.number(),
  weak_threshold: z.number(),
});
export type LiveHealth = z.infer<typeof LiveHealth>;

export interface PlanEvidence {
  text: string | null;
  quote: string | null;
  postingTitle: string | null;
  organisation: string | null;
  postingId: string | null;
  statementId: string | null;
  grounded: boolean | null;
  nPostings: number | null;
}
export interface PlanTask {
  rank: number;
  id: string;
  name: string;
  score: number | null;
  evidence: PlanEvidence[];
}
export interface PlanSkill {
  rank: number;
  id: number;
  name: string;
  score: number | null;
  direct: number | null;
  viaTasks: number | null;
  /** Upstream linked_task is the task NAME (initiative_engine.py: tasks["task"]); the id is resolved from this plan's tasks. */
  linkedTask: string | null;
  linkedTaskId: string | null;
  group: string | null;
  domain: string | null;
  evidence: PlanEvidence[];
}
export interface CanonicalPlan {
  initiative: string;
  origin: "live-api" | "supabase";
  status: "supported" | "partial" | "out_of_scope";
  weakMatch: boolean;
  topTaskScore: number;
  phrases: string[];
  tasks: PlanTask[];
  skills: PlanSkill[];
  seniority: Record<string, number> | null;
}

export function normEvidence(e: z.infer<typeof UpstreamEvidence>): PlanEvidence {
  return {
    text: e.text ?? null,
    quote: e.quote ?? null,
    postingTitle: e.posting_title ?? null,
    organisation: e.agency ?? null,
    postingId: e.posting_id === null || e.posting_id === undefined ? null : String(e.posting_id),
    statementId: e.statement_id ?? null,
    grounded: e.grounded ?? null,
    nPostings: e.n_postings ?? null,
  };
}

function taskIdByName(tasks: { id: string; name: string }[]) {
  const m = new Map(tasks.map((t) => [t.name, t.id]));
  return (name: string | null) => (name ? (m.get(name) ?? null) : null);
}

export function fromLive(r: LivePlanResponse): CanonicalPlan {
  const tid = taskIdByName(r.tasks);
  return {
    initiative: r.initiative,
    origin: "live-api",
    status: r.status,
    weakMatch: r.weak_match,
    topTaskScore: r.top_task_score,
    phrases: r.phrases,
    // /plan has no rank field; its arrays are already in rank order (InitiativeEngine.run sorts them).
    tasks: r.tasks.map((t, k) => ({ rank: k + 1, id: t.id, name: t.name, score: t.score, evidence: t.evidence.map(normEvidence) })),
    skills: r.skills.map((x, k) => ({
      rank: k + 1,
      id: x.id,
      name: x.name,
      score: x.score,
      direct: x.direct,
      viaTasks: x.via_tasks,
      linkedTask: x.linked_task,
      linkedTaskId: tid(x.linked_task),
      group: x.group ?? null,
      domain: x.domain ?? null,
      evidence: x.evidence.map(normEvidence),
    })),
    seniority: r.seniority ?? null,
  };
}

export function fromSupabase(r: SupabaseInitiativeRow): CanonicalPlan {
  const tid = taskIdByName(r.tasks.map((t) => ({ id: t.task_id, name: t.name })));
  return {
    initiative: r.initiative,
    origin: "supabase",
    status: r.status,
    weakMatch: r.weak_match,
    topTaskScore: r.top_task_score,
    phrases: r.phrases ?? [],
    tasks: [...r.tasks]
      .sort((a, b) => a.rank - b.rank)
      .map((t) => ({ rank: t.rank, id: t.task_id, name: t.name, score: t.score, evidence: t.evidence.map(normEvidence) })),
    skills: [...r.skills]
      .sort((a, b) => a.rank - b.rank)
      .map((x) => ({
        rank: x.rank,
        id: x.skill_id,
        name: x.name,
        score: x.score,
        direct: x.direct,
        viaTasks: x.via_tasks,
        linkedTask: x.linked_task,
        linkedTaskId: tid(x.linked_task),
        group: null,
        domain: null,
        evidence: x.evidence.map(normEvidence),
      })),
    seniority: r.seniority ?? null,
  };
}

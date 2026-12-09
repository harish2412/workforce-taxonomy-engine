import type { z } from "zod";
import {
  EvaluationFile,
  InitiativesFile,
  Manifest,
  PostingsIndex,
  ProjectionFile,
  RelationshipsFile,
  SeniorityFile,
  SkillStatementsFile,
  SkillsFile,
  TaskStatementsFile,
  TasksFile,
  WorkforceFile,
} from "@/schemas/snapshot";

/** Every snapshot file, its schema and whether the core app needs it. */
export const SNAPSHOT_FILES = {
  manifest: { file: "manifest.json", schema: Manifest, required: true },
  skills: { file: "skills.json", schema: SkillsFile, required: true },
  tasks: { file: "tasks.json", schema: TasksFile, required: true },
  skillStatements: { file: "skill_statements.json", schema: SkillStatementsFile, required: true },
  taskStatements: { file: "task_statements.json", schema: TaskStatementsFile, required: true },
  relationships: { file: "relationships.json", schema: RelationshipsFile, required: true },
  postingsIndex: { file: "postings_index.json", schema: PostingsIndex, required: true },
  workforce: { file: "workforce.json", schema: WorkforceFile, required: true },
  seniority: { file: "seniority.json", schema: SeniorityFile, required: true },
  evaluation: { file: "evaluation.json", schema: EvaluationFile, required: true },
  initiatives: { file: "initiatives.json", schema: InitiativesFile, required: true },
  projectionSkills: { file: "projection_skills.json", schema: ProjectionFile, required: false },
  projectionTasks: { file: "projection_tasks.json", schema: ProjectionFile, required: false },
} as const satisfies Record<string, { file: string; schema: z.ZodType; required: boolean }>;

export type SnapshotKey = keyof typeof SNAPSHOT_FILES;
export type SnapshotData<K extends SnapshotKey> = z.infer<(typeof SNAPSHOT_FILES)[K]["schema"]>;

import type { SnapshotData } from "./registry";

export interface SkillStatement {
  id: string;
  text: string;
  topic: number;
  nPostings: number;
  nMentions: number;
  category: string;
  level: string;
}
export interface TaskStatement {
  id: string;
  taskId: string;
  text: string;
  quote: string;
  jobId: number;
  grounding: string | null;
}

export const decodeSkillStatements = (f: SnapshotData<"skillStatements">): SkillStatement[] =>
  f.rows.map(([id, text, topic, nPostings, nMentions, category, level]) => ({ id, text, topic, nPostings, nMentions, category, level }));

export const decodeTaskStatements = (f: SnapshotData<"taskStatements">): TaskStatement[] =>
  f.rows.map(([id, taskId, text, quote, jobId, grounding]) => ({ id, taskId, text, quote, jobId, grounding }));

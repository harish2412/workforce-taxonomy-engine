export interface DeckData {
  counts: Record<string, number>;
  snapshotVersion: string;
  skillDomains: { id: string; name: string; statements: number; topics: number; req: boolean }[];
  taskDomains: { id: string; name: string; statements: number; topics: number }[];
  skillExamples: { name: string; group: string; size: number }[];
  taskExamples: { id: string; name: string; group: string; size: number }[];
  pairs: { task: string; skill: string; semantic: number; cooccurrence: number; affinity: number; shared: number }[];
  extraction: { method: string; f1: number; ci: string; selected: boolean }[];
  clustering: { method: string; ari: number; silhouette: number }[];
  gold: { taskHit1: number | null; taskHit3: number | null; skillHit3: number | null; skillHit5: number | null };
  scope: { threeWay: number; inOut: number; outCaught: number; auc: number; threshold: number; n: number; examples: { text: string; status: "supported" | "partial" | "out_of_scope"; score: number; topTask: string }[] };
  grounding: { task: number | null; taskTotal: number | null; skill: number | null; skillTotal: number | null };
  seniority: { jsAccuracy: number | null; threeBand: number | null; title: number | null; topSenior: { skill: string; lift: number }[] };
  esco: number;
  recordedExample: { id: string; text: string; tasks: string[]; skills: string[]; score: number; status: string | null } | null;
  fullPlansAvailable: boolean;
  missing: { id: string; detail: string }[];
}

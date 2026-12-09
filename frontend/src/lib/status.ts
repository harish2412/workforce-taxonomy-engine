export type ScopeStatus = "supported" | "partial" | "out_of_scope";
export type PlanAvailability = "available" | "partial-evaluation" | "integration-pending" | "unavailable";

export const SCOPE_META: Record<ScopeStatus, { label: string; tone: "verified" | "partial" | "out"; glyph: string; explain: string }> = {
  supported: {
    label: "Supported",
    tone: "verified",
    glyph: "●",
    explain: "Two or more of the top-5 tasks score at or above the weak-match threshold.",
  },
  partial: {
    label: "Partial",
    tone: "partial",
    glyph: "◐",
    explain: "Exactly one of the top-5 tasks scores at or above the weak-match threshold.",
  },
  out_of_scope: {
    label: "Out of scope",
    tone: "out",
    glyph: "○",
    explain: "No top-5 task reaches the weak-match threshold: the postings probably do not describe this work.",
  },
};

export const AVAILABILITY_META: Record<PlanAvailability, { label: string; explain: string }> = {
  available: { label: "Full plan", explain: "Complete response with per-item scores and evidence." },
  "partial-evaluation": {
    label: "Evaluation output",
    explain: "Genuine engine outputs recorded by the team's evaluation runs (ranked names, top score, status) — not a complete plan.",
  },
  "integration-pending": {
    label: "Integration pending",
    explain: "No genuine engine output for this initiative exists in the local artifacts yet.",
  },
  unavailable: { label: "Unavailable", explain: "The configured service did not return a result." },
};

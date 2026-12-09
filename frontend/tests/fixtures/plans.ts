/**
 * SYNTHETIC TEST FIXTURES — shapes only. These values are invented to exercise the normalisers and must never be
 * rendered or reported as analytical results. Field names mirror src/api.py (/plan) and src/export_supabase.py.
 */
export const FIXTURE_LIVE_PLAN = {
  id: null,
  initiative: "FIXTURE initiative",
  source: "user",
  status: "partial",
  weak_match: false,
  top_task_score: 0.5,
  phrases: ["fixture phrase"],
  tasks: [
    { id: "OT900", name: "Fixture task A", score: 0.5, evidence: [{ text: "t", quote: "fixture quote", posting_title: "Fixture posting", posting_id: 1, grounded: true }] },
    { id: "OT901", name: "Fixture task B", score: 0.4, evidence: [] },
  ],
  skills: [
    { id: 900, name: "Fixture skill", score: 0.3, direct: 0.2, via_tasks: 0.1, linked_task: "Fixture task A", group: "Fixture group", domain: "Fixture domain", evidence: [{ text: "s", n_postings: 3 }] },
  ],
  seniority: { junior: 0.2, mid: 0.5, senior: 0.3 },
};

export const FIXTURE_SUPABASE_ROW = {
  id: "fixture-1",
  initiative: "FIXTURE initiative",
  source: "demo",
  status: "supported",
  weak_match: false,
  top_task_score: 0.5,
  phrases: null,
  tasks: [
    { rank: 2, task_id: "OT901", name: "Fixture task B", score: 0.4, evidence: [] },
    { rank: 1, task_id: "OT900", name: "Fixture task A", score: 0.5, evidence: [] },
  ],
  skills: [{ rank: 1, skill_id: 900, name: "Fixture skill", score: 0.3, direct: 0.2, via_tasks: 0.1, linked_task: null, evidence: [] }],
  seniority: null,
  expected_status: null,
};

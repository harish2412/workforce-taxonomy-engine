import { fromLive, fromSupabase, LivePlanResponse, SupabaseInitiativeRow } from "@/schemas/plan";
import { FIXTURE_LIVE_PLAN, FIXTURE_SUPABASE_ROW } from "../fixtures/plans";

describe("plan normalisers", () => {
  it("normalises a /plan response, adding ranks in response order", () => {
    const p = fromLive(LivePlanResponse.parse(FIXTURE_LIVE_PLAN));
    expect(p.origin).toBe("live-api");
    expect(p.tasks.map((t) => [t.rank, t.id])).toEqual([[1, "OT900"], [2, "OT901"]]);
    expect(p.skills[0]).toMatchObject({ id: 900, viaTasks: 0.1, linkedTask: "Fixture task A", linkedTaskId: "OT900", group: "Fixture group" });
    expect(p.tasks[0]!.evidence[0]).toMatchObject({ quote: "fixture quote", postingId: "1", grounded: true, organisation: null });
  });
  it("normalises a Supabase row: sorts by rank, maps task_id/skill_id, keeps absent fields null", () => {
    const p = fromSupabase(SupabaseInitiativeRow.parse(FIXTURE_SUPABASE_ROW));
    expect(p.origin).toBe("supabase");
    expect(p.tasks.map((t) => t.id)).toEqual(["OT900", "OT901"]);
    expect(p.phrases).toEqual([]);
    expect(p.skills[0]!.group).toBeNull();
    expect(p.skills[0]!.linkedTaskId).toBeNull();
    expect(p.seniority).toBeNull();
  });
  it("rejects malformed upstream payloads", () => {
    expect(LivePlanResponse.safeParse({ ...FIXTURE_LIVE_PLAN, status: "maybe" }).success).toBe(false);
    expect(SupabaseInitiativeRow.safeParse({ ...FIXTURE_SUPABASE_ROW, tasks: [{ name: "x" }] }).success).toBe(false);
  });
});

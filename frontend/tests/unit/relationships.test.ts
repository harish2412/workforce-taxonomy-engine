import { RelIndex } from "@/lib/relationships";
import type { RelationshipsFile } from "@/schemas/snapshot";

// SYNTHETIC 2×3 matrix (fixture) to exercise indexing and ranking only.
const r: RelationshipsFile = {
  taskIds: ["OT900", "OT901"],
  skillIds: [10, 11, 12],
  taskPostings: [5, 4],
  skillPostings: [3, 2, 1],
  cooccurrenceWeight: 0.5,
  semantic: [[0.6, 0.7, 0.5], [0.55, 0.65, 0.8]],
  cooccurrence: [[0.1, 0, 0.2], [0, 0.3, 0.05]],
  affinity: [[0.62, 0.6, 0.66], [0.52, 0.72, 0.7]],
  shared: [[2, 0, 1], [0, 2, 1]],
  rank: [[2, 3, 1], [3, 1, 2]],
  source: "fixture",
};

describe("RelIndex", () => {
  const idx = new RelIndex(r);
  it("looks up a pair by ids", () => {
    expect(idx.pair("OT901", 11)).toMatchObject({ affinity: 0.72, semantic: 0.65, shared: 2, rank: 1 });
    expect(idx.pair("OT999", 11)).toBeNull();
  });
  it("ranks skills for a task by the chosen metric", () => {
    expect(idx.topSkillsForTask("OT900", 2).map((p) => p.skillId)).toEqual([12, 10]);
    expect(idx.topSkillsForTask("OT900", 3, "semantic").map((p) => p.skillId)).toEqual([11, 10, 12]);
  });
  it("ranks tasks for a skill and reports ranges", () => {
    expect(idx.topTasksForSkill(10, 1)[0]!.taskId).toBe("OT900");
    expect(idx.range("shared")).toEqual([0, 2]);
  });
  it("collects each task's strongest links", () => {
    expect(idx.strongest({ perTask: 1, metric: "affinity" }).map((p) => `${p.taskId}-${p.skillId}`)).toEqual(["OT900-12", "OT901-11"]);
  });
});

/** Integration: validates the REAL snapshot in public/data against its schemas and cross-file invariants. */
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { checkIntegrity } from "@/lib/data/integrity";
import { RelIndex } from "@/lib/relationships";
import { skillTree, taskTree } from "@/lib/hierarchy";
import { PostingDetail } from "@/schemas/snapshot";
import { DATA_DIR, readSnapshot } from "../../scripts/read-snapshot";

const d = {
  manifest: readSnapshot("manifest"),
  skills: readSnapshot("skills"),
  tasks: readSnapshot("tasks"),
  relationships: readSnapshot("relationships"),
  skillStatements: readSnapshot("skillStatements"),
  taskStatements: readSnapshot("taskStatements"),
  postingsIndex: readSnapshot("postingsIndex"),
  initiatives: readSnapshot("initiatives"),
};

describe("local snapshot", () => {
  it("passes every cross-file integrity check", () => {
    expect(checkIntegrity(d).filter((i) => i.level === "error")).toEqual([]);
  });

  it("matches the documented corpus figures", () => {
    const c = d.manifest.counts;
    expect(d.postingsIndex).toHaveLength(400);
    expect(d.skills.topics).toHaveLength(129);
    expect(d.skills.topics.filter((t) => t.isRequirement).map((t) => t.id).sort((a, b) => a - b)).toEqual([41, 115]);
    expect(d.tasks.topics).toHaveLength(70);
    expect(d.relationships.taskIds.length * d.relationships.skillIds.length).toBe(c.taskSkillPairs);
    expect(d.taskStatements.rows).toHaveLength(c.taskStatements!);
    expect(d.skills.topics.reduce((a, t) => a + t.size, 0)).toBe(c.skillStatementsInTopics);
  });

  it("builds a complete domain → group → topic tree", () => {
    const s = skillTree(d.skills);
    expect(s.flatMap((x) => x.groups).length).toBe(d.manifest.counts.skillGroups);
    expect(s.reduce((a, x) => a + x.topics, 0)).toBe(129);
    expect(s.at(-1)?.isRequirement).toBe(true);
    expect(taskTree(d.tasks).reduce((a, x) => a + x.topics, 0)).toBe(70);
  });

  it("stores shared-posting counts consistent with the posting index", () => {
    const rel = new RelIndex(d.relationships);
    let checked = 0;
    for (const t of d.relationships.taskIds.slice(0, 12))
      for (const p of rel.topSkillsForTask(t, 5)) {
        const both = d.postingsIndex.filter((x) => x.taskTopics.includes(p.taskId) && x.skillTopics.includes(p.skillId)).length;
        expect(both).toBe(p.shared);
        checked++;
      }
    expect(checked).toBe(60);
  });

  it("keeps initiative outputs genuine: no full plans, ids resolve, scope matches the rule", () => {
    expect(d.initiatives.fullPlansAvailable).toBe(false);
    const tIds = new Set(d.tasks.topics.map((t) => t.id));
    for (const e of d.initiatives.initiatives) {
      expect(e.fullPlan).toBeNull();
      for (const t of e.evaluation?.topTasks ?? []) expect(tIds.has(String(t.id))).toBe(true);
      if (e.scope) {
        const n = e.scope.tasksAboveThreshold;
        const rule = n === 0 ? "out_of_scope" : n === 1 ? "partial" : "supported";
        expect(e.scope.predictedStatus).toBe(rule);
      }
    }
  });

  it("evidence spans in every posting point at their quotes, and contact details are masked", () => {
    const dir = path.join(DATA_DIR, "postings");
    const files = readdirSync(dir);
    expect(files).toHaveLength(400);
    let mismatch = 0;
    for (const f of files) {
      const p = PostingDetail.parse(JSON.parse(readFileSync(path.join(dir, f), "utf8")));
      for (const x of [...p.tasks, ...p.skills]) if (x.span && p.description.slice(x.span[0], x.span[1]) !== x.quote) mismatch++;
      expect(p.description).not.toMatch(/[\w.+-]+@[\w-]+\.[\w.]+/);
    }
    expect(mismatch).toBe(0);
  });

  it("ships only low-dimensional projections, never raw embeddings", () => {
    for (const k of ["projectionSkills", "projectionTasks"] as const) {
      const p = readSnapshot(k);
      expect(p.d2[0]).toHaveLength(2);
      expect(p.d3[0]).toHaveLength(3);
    }
    const sizes = readdirSync(DATA_DIR).filter((f) => f.endsWith(".json")).map((f) => readFileSync(path.join(DATA_DIR, f)).length);
    expect(Math.max(...sizes)).toBeLessThan(5_000_000);
  });
});

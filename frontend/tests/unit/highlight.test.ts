import { findAll, segment } from "@/lib/highlight";

describe("segment", () => {
  const text = "Manage budgets and lead teams";
  it("keeps overlapping annotations on the shared segment", () => {
    const segs = segment(text, [
      { id: "a", start: 0, end: 14, kind: "skill" },
      { id: "b", start: 7, end: 29, kind: "task" },
    ]);
    expect(segs.map((s) => s.text).join("")).toBe(text);
    const overlap = segs.find((s) => s.text === "budgets");
    expect(overlap?.annotations.map((a) => a.id).sort()).toEqual(["a", "b"]);
  });
  it("drops invalid spans instead of throwing", () => {
    const segs = segment(text, [{ id: "x", start: 10, end: 999, kind: "skill" }, { id: "y", start: 5, end: 5, kind: "skill" }]);
    expect(segs).toHaveLength(1);
    expect(segs[0]!.annotations).toHaveLength(0);
  });
});

describe("findAll", () => {
  it("finds case-insensitive, non-overlapping matches", () => {
    expect(findAll("Data data DATA", "data")).toEqual([[0, 4], [5, 9], [10, 14]]);
  });
  it("ignores queries shorter than two characters", () => {
    expect(findAll("abc", "a")).toEqual([]);
  });
});

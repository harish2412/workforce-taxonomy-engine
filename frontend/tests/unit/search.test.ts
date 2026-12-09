import { normalize, score, search, type SearchItem } from "@/lib/search";

const items: SearchItem[] = [
  { id: "1", type: "skill", title: "Clinical Nursing & Patient Care", href: "/a" },
  { id: "2", type: "skill", title: "Cloud Infrastructure & SaaS Migration", href: "/b" },
  { id: "3", type: "task", title: "Plan and deliver clinical patient care", href: "/c" },
];

describe("lexical search", () => {
  it("normalises accents and punctuation", () => {
    expect(normalize("  Café — Résumé ")).toBe("cafe resume");
  });
  it("ranks exact > prefix > word prefix > substring", () => {
    expect(score("cloud", "Cloud")).toBeGreaterThan(score("cloud", "Cloud Infrastructure"));
    expect(score("cloud", "Cloud Infrastructure")).toBeGreaterThan(score("infra", "Cloud Infrastructure"));
    expect(score("infra", "Cloud Infrastructure")).toBeGreaterThan(score("frastr", "Cloud Infrastructure"));
  });
  it("returns nothing for an empty query and matches on words", () => {
    expect(search(items, "   ")).toEqual([]);
    expect(search(items, "patient care").map((i) => i.id)).toEqual(expect.arrayContaining(["1", "3"]));
  });
});

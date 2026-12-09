import { fmt, pluralize, titleCase } from "@/lib/utils";

describe("fmt — unavailable is never zero", () => {
  it.each([null, undefined, NaN, Infinity, "0.5", {}])("returns an em dash for %s", (v) => {
    expect(fmt.int(v)).toBe("—");
    expect(fmt.pct(v)).toBe("—");
    expect(fmt.score(v)).toBe("—");
    expect(fmt.lift(v)).toBe("—");
  });
  it("formats real numbers, including a genuine zero", () => {
    expect(fmt.int(7568)).toBe("7,568");
    expect(fmt.pct(0.9379)).toBe("93.8%");
    expect(fmt.pct0(0)).toBe("0%");
    expect(fmt.score(0.6094)).toBe("0.609");
    expect(fmt.lift(2.594)).toBe("2.59×");
  });
  it("pluralizes and title-cases", () => {
    expect(pluralize(1, "topic")).toBe("1 topic");
    expect(pluralize(1200, "topic")).toBe("1,200 topics");
    expect(titleCase("out_of_scope")).toBe("Out Of Scope");
  });
});

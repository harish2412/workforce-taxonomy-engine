import { toCSV } from "@/lib/export";

describe("toCSV", () => {
  it("quotes separators and neutralises formula injection", () => {
    const csv = toCSV([{ a: "=SUM(A1)", b: 'say "hi", ok', c: null, d: "+1", e: 3 }]);
    const [header, row] = csv.split("\n");
    expect(header).toBe("a,b,c,d,e");
    expect(row).toBe(`'=SUM(A1),"say ""hi"", ok",,'+1,3`);
  });
});

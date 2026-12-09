import { fireEvent, render, screen, within } from "@testing-library/react";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "@/components/common/data-table";

type Row = { id: string; name: string; n: number };
const rows: Row[] = [
  { id: "a", name: "Alpha", n: 3 },
  { id: "b", name: "Beta", n: 10 },
  { id: "c", name: "Gamma", n: 1 },
];
const cols: ColumnDef<Row, unknown>[] = [
  { accessorKey: "name", header: "Name" },
  { accessorKey: "n", header: "Count" },
];

describe("DataTable", () => {
  it("sorts by the initial sort and toggles on header click", () => {
    render(<DataTable caption="t" data={rows} columns={cols} getRowId={(r) => r.id} initialSort={[{ id: "n", desc: true }]} />);
    const names = () => screen.getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell")[0]!.textContent);
    expect(names()).toEqual(["Beta", "Alpha", "Gamma"]);
    fireEvent.click(screen.getByRole("button", { name: /name/i }));
    expect(names()[0]).toBe("Alpha");
  });
  it("activates rows from the keyboard and shows an empty state", () => {
    const onRow = vi.fn();
    const { rerender } = render(<DataTable caption="t" data={rows} columns={cols} getRowId={(r) => r.id} onRowClick={onRow} />);
    fireEvent.keyDown(screen.getAllByRole("row")[1]!, { key: "Enter" });
    expect(onRow).toHaveBeenCalledWith(rows[0]);
    rerender(<DataTable caption="t" data={[]} columns={cols} getRowId={(r) => r.id} empty="Nothing here" />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});

"use client";
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import { useRef, useState } from "react";
import { cn } from "@/lib/utils";

declare module "@tanstack/react-table" {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData, TValue> {
    align?: "left" | "right" | "center";
    width?: number | string;
    className?: string;
  }
}

/**
 * Sortable table with optional row virtualisation (for the 400-posting and 5,480-statement lists).
 * Rows are real <tr> elements so screen readers keep table semantics.
 */
export function DataTable<T>({
  data,
  columns,
  onRowClick,
  selectedId,
  getRowId,
  height,
  initialSort,
  rowHeight = 36,
  empty = "No rows",
  className,
  caption,
}: {
  data: T[];
  columns: ColumnDef<T, unknown>[];
  onRowClick?: (row: T) => void;
  selectedId?: string | null;
  getRowId: (row: T) => string;
  height?: number | string;
  initialSort?: SortingState;
  rowHeight?: number;
  empty?: string;
  className?: string;
  caption: string;
}) {
  const [sorting, setSorting] = useState<SortingState>(initialSort ?? []);
  // TanStack Table/Virtual return non-memoisable APIs; React Compiler skips this component by design.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getRowId: (r) => getRowId(r),
  });
  const rows = table.getRowModel().rows;
  const scroller = useRef<HTMLDivElement>(null);
  const virtual = height !== undefined && rows.length > 60;
  const v = useVirtualizer({ count: rows.length, getScrollElement: () => scroller.current, estimateSize: () => rowHeight, overscan: 12, enabled: virtual });
  const items = virtual ? v.getVirtualItems() : null;
  const padTop = items && items.length ? items[0]!.start : 0;
  const padBottom = items && items.length ? v.getTotalSize() - items[items.length - 1]!.end : 0;
  const visible = items ? items.map((i) => rows[i.index]!) : rows;
  const nCols = table.getVisibleLeafColumns().length;

  return (
    <div ref={scroller} className={cn("relative overflow-auto", className)} style={height !== undefined ? { height } : undefined}>
      <table className="w-full border-separate border-spacing-0 text-[13px]">
        <caption className="sr-only">{caption}</caption>
        <thead className="sticky top-0 z-10">
          {table.getHeaderGroups().map((hg) => (
            <tr key={hg.id}>
              {hg.headers.map((h) => {
                const meta = h.column.columnDef.meta;
                const sorted = h.column.getIsSorted();
                const canSort = h.column.getCanSort();
                return (
                  <th
                    key={h.id}
                    scope="col"
                    aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined}
                    style={{ width: meta?.width }}
                    className={cn(
                      "border-b border-border bg-raised px-3 py-2.5 text-xs font-medium whitespace-nowrap text-muted",
                      meta?.align === "right" ? "text-right" : meta?.align === "center" ? "text-center" : "text-left",
                    )}
                  >
                    {h.isPlaceholder ? null : canSort ? (
                      <button
                        type="button"
                        onClick={h.column.getToggleSortingHandler()}
                        className={cn("inline-flex items-center gap-1 hover:text-fg", meta?.align === "right" && "flex-row-reverse")}
                      >
                        {flexRender(h.column.columnDef.header, h.getContext())}
                        {sorted === "asc" ? <ArrowUp className="size-3" /> : sorted === "desc" ? <ArrowDown className="size-3" /> : <ChevronsUpDown className="size-3 opacity-40" />}
                      </button>
                    ) : (
                      flexRender(h.column.columnDef.header, h.getContext())
                    )}
                  </th>
                );
              })}
            </tr>
          ))}
        </thead>
        <tbody>
          {padTop > 0 && <tr aria-hidden style={{ height: padTop }}><td colSpan={nCols} /></tr>}
          {visible.map((r) => {
            const sel = selectedId != null && r.id === selectedId;
            return (
              <tr
                key={r.id}
                onClick={onRowClick ? () => onRowClick(r.original) : undefined}
                onKeyDown={onRowClick ? (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onRowClick(r.original)) : undefined}
                tabIndex={onRowClick ? 0 : undefined}
                aria-selected={onRowClick ? sel : undefined}
                style={{ height: rowHeight }}
                className={cn(
                  "group",
                  onRowClick && "cursor-pointer",
                  sel ? "bg-accent/[0.08]" : onRowClick && "hover:bg-surface-2",
                )}
              >
                {r.getVisibleCells().map((c, k) => {
                  const meta = c.column.columnDef.meta;
                  return (
                    <td
                      key={c.id}
                      className={cn(
                        "border-b border-border/70 px-3 py-1.5 align-middle text-fg-2",
                        meta?.align === "right" ? "text-right" : meta?.align === "center" ? "text-center" : "text-left",
                        k === 0 && sel && "shadow-[inset_2px_0_0_var(--accent)]",
                        meta?.className,
                      )}
                    >
                      {flexRender(c.column.columnDef.cell, c.getContext())}
                    </td>
                  );
                })}
              </tr>
            );
          })}
          {padBottom > 0 && <tr aria-hidden style={{ height: padBottom }}><td colSpan={nCols} /></tr>}
          {rows.length === 0 && (
            <tr>
              <td colSpan={nCols} className="px-3 py-10 text-center text-sm text-muted">{empty}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

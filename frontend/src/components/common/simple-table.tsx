import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface Col<T> {
  key: string;
  header: ReactNode;
  cell: (r: T) => ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
}

/** Static, server-renderable table for small result sets. */
export function SimpleTable<T>({ rows, cols, caption, highlight, className, dense }: { rows: T[]; cols: Col<T>[]; caption: string; highlight?: (r: T) => boolean; className?: string; dense?: boolean }) {
  return (
    <div className={cn("overflow-x-auto", className)}>
      <table className="w-full border-separate border-spacing-0 text-[12.5px]">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c.key} scope="col" className={cn("border-b border-border bg-raised px-3 py-2.5 text-xs font-medium whitespace-nowrap text-muted", c.align === "right" ? "text-right" : c.align === "center" ? "text-center" : "text-left")}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => {
            const hl = highlight?.(r);
            return (
              <tr key={i} className={cn(hl && "bg-accent/[0.07]")}>
                {cols.map((c, k) => (
                  <td key={c.key} className={cn("border-b border-border/70 px-3 text-fg-2", dense ? "py-1.5" : "py-2", c.align === "right" ? "text-right" : c.align === "center" ? "text-center" : "text-left", k === 0 && hl && "shadow-[inset_2px_0_0_var(--accent)]", c.className)}>
                    {c.cell(r)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

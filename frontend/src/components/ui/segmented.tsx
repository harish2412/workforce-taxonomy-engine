"use client";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Small controlled segmented control (radio-group semantics). */
export function Segmented<T extends string>({
  value,
  onChange,
  options,
  label,
  className,
  size = "sm",
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: ReactNode; title?: string }[];
  label: string;
  className?: string;
  size?: "sm" | "md";
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cn("inline-flex items-center gap-0.5 rounded-full border border-border bg-surface-2 p-1 backdrop-blur-md", className)}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          title={o.title}
          onClick={() => onChange(o.value)}
          className={cn(
            "inline-flex items-center justify-center gap-1.5 rounded-full px-3 font-medium text-muted transition-[background,color,box-shadow] duration-200 hover:text-fg [&_svg]:size-3.5",
            size === "sm" ? "h-7 text-xs" : "h-8 px-4 text-[13px]",
            value === o.value && "bg-raised text-fg shadow-[0_1px_2px_rgb(0_0_0/0.12),0_4px_12px_-6px_rgb(0_0_0/0.25)]",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

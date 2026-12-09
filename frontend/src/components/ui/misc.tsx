import type { HTMLAttributes, ReactNode } from "react";
import type React from "react";
import { cn } from "@/lib/utils";

export function Kbd({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <kbd className={cn("inline-flex h-5 min-w-5 items-center justify-center rounded-md border border-border bg-surface-3 px-1 text-[10.5px] leading-none font-medium text-muted", className)}>
      {children}
    </kbd>
  );
}

export function Skeleton({ className, ...p }: HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden className={cn("animate-pulse rounded-md bg-surface-3", className)} {...p} />;
}

export function Switch({
  checked,
  onChange,
  label,
  className,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("inline-flex cursor-pointer items-center gap-2 text-xs text-fg-2 select-none", className)}>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn("relative h-4 w-7 rounded-full border transition-colors", checked ? "border-accent bg-accent" : "border-border-strong bg-surface-3")}
      >
        <span className={cn("absolute top-1/2 size-3 -translate-y-1/2 rounded-full bg-white shadow transition-[left]", checked ? "left-[13px]" : "left-px")} />
      </button>
      {label}
    </label>
  );
}

export function Separator({ className, vertical }: { className?: string; vertical?: boolean }) {
  return <div role="separator" className={cn(vertical ? "h-4 w-px" : "h-px w-full", "bg-border", className)} />;
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("text-xs font-medium text-muted", className)}>{children}</div>;
}

/** Horizontal proportion bar. Missing values render as an explicit hatched "unavailable" bar, not zero. */
export function Meter({ value, max = 1, color = "var(--accent)", className, label }: { value: number | null | undefined; max?: number; color?: string; className?: string; label?: string }) {
  const ok = typeof value === "number" && Number.isFinite(value);
  const w = ok ? Math.max(0, Math.min(1, value / max)) * 100 : 0;
  return (
    <div role="meter" aria-label={label} aria-valuenow={ok ? value : undefined} aria-valuemin={0} aria-valuemax={max}
      className={cn("h-1.5 w-full overflow-hidden rounded-full bg-surface-3", !ok && "bg-[repeating-linear-gradient(45deg,var(--surface-3)_0_4px,transparent_4px_8px)]", className)}>
      {ok ? <div className="h-full rounded-full" style={{ width: `${w}%`, background: color }} /> : null}
    </div>
  );
}

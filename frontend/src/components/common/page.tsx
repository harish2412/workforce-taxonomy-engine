import type { ReactNode } from "react";
import { ChevronRight, Info } from "lucide-react";
import { Tip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/** Page frame. Top padding clears the floating navigation. */
export function Page({ children, className, wide }: { children: ReactNode; className?: string; wide?: boolean }) {
  return <div className={cn("mx-auto w-full px-4 pt-28 pb-20 sm:px-8 lg:px-12", wide ? "max-w-[1600px]" : "max-w-[1280px]", className)}>{children}</div>;
}

export function PageHeader({
  title,
  description,
  eyebrow,
  actions,
  meta,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  /** Kept for API compatibility; rendered as quiet context, never as an all-caps label. */
  eyebrow?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("mb-10 flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between", className)}>
      <div className="min-w-0 max-w-3xl">
        {eyebrow ? <div className="mb-3 text-[13px] font-medium text-muted">{eyebrow}</div> : null}
        <h1 className="text-[34px] leading-[1.08] font-semibold tracking-[-0.035em] text-fg sm:text-[42px]">{title}</h1>
        {description ? <p className="mt-3 max-w-[62ch] text-[16px] leading-relaxed text-muted">{description}</p> : null}
        {meta ? <div className="mt-4 flex flex-wrap items-center gap-1.5">{meta}</div> : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function InfoTip({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <Tip content={children}>
      <button type="button" aria-label="More information" className={cn("inline-flex text-faint hover:text-muted", className)}>
        <Info className="size-3.5" />
      </button>
    </Tip>
  );
}

export function Stat({
  label,
  value,
  sub,
  info,
  accent,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  info?: ReactNode;
  accent?: string;
  className?: string;
}) {
  return (
    <div className={cn("glass relative rounded-[20px] px-5 py-4.5", className)}>
      <div className="flex items-center gap-1.5 text-[13px] text-muted">
        {accent ? <span aria-hidden className="size-1.5 rounded-full" style={{ background: accent }} /> : null}
        {label}
        {info ? <InfoTip>{info}</InfoTip> : null}
      </div>
      <div className="num mt-2 text-[28px] leading-none font-semibold tracking-[-0.03em] text-fg">{value}</div>
      {sub ? <div className="mt-2 text-xs leading-snug text-faint">{sub}</div> : null}
    </div>
  );
}

/** Citation line under analytical views: which committed artifact(s) the numbers come from. Quiet by design. */
export function Provenance({ sources, note, className }: { sources: string[]; note?: ReactNode; className?: string }) {
  return (
    <details className={cn("disclosure group text-2xs text-faint", className)}>
      <summary className="inline-flex items-center gap-1 rounded-full px-1 py-0.5 hover:text-muted">
        <ChevronRight className="chev size-3" />
        Source{sources.length > 1 ? `s (${sources.length})` : ""}
        {note ? <span className="ml-1 hidden text-faint sm:inline">· {note}</span> : null}
      </summary>
      <div className="disclosure-body mt-1.5 flex flex-wrap gap-1 pl-4">
        {sources.map((s) => (
          <code key={s} className="rounded-md border border-border bg-surface-2 px-1.5 py-px text-[10.5px] text-muted">
            {s}
          </code>
        ))}
        {note ? <span className="w-full pt-1 sm:hidden">{note}</span> : null}
      </div>
    </details>
  );
}

/** Progressive disclosure: secondary detail stays one click away. Native <details>, so it works without JS. */
export function Disclosure({
  title,
  hint,
  children,
  defaultOpen,
  className,
  id,
}: {
  title: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
  id?: string;
}) {
  return (
    <details id={id} open={defaultOpen} className={cn("disclosure glass scroll-mt-28 rounded-[20px]", className)}>
      <summary className="flex items-center gap-3 rounded-[20px] px-5 py-4 transition-colors hover:bg-surface-2">
        <span className="chev flex size-6 shrink-0 items-center justify-center rounded-full bg-surface-3 text-muted">
          <ChevronRight className="size-3.5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[14px] font-medium text-fg">{title}</span>
          {hint ? <span className="mt-0.5 block text-xs text-muted">{hint}</span> : null}
        </span>
      </summary>
      <div className="disclosure-body space-y-4 px-5 pb-5">{children}</div>
    </details>
  );
}

import type { ReactNode } from "react";
import { AlertTriangle, CircleDashed, PlugZap, SearchX } from "lucide-react";
import { cn } from "@/lib/utils";

function Frame({ icon, title, children, action, tone = "muted", className }: { icon: ReactNode; title: ReactNode; children?: ReactNode; action?: ReactNode; tone?: "muted" | "out" | "partial" | "initiative"; className?: string }) {
  const c = { muted: "text-faint", out: "text-out", partial: "text-partial", initiative: "text-initiative" }[tone];
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-10 text-center", className)}>
      <div className={cn("mb-4 flex size-11 items-center justify-center rounded-2xl border border-border bg-surface-2 [&_svg]:size-5", c)}>{icon}</div>
      <div className="text-[15px] font-medium tracking-tight text-fg">{title}</div>
      {children ? <div className="mt-2 max-w-md text-[13px] leading-relaxed text-muted">{children}</div> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export const EmptyState = (p: { title: ReactNode; children?: ReactNode; action?: ReactNode; className?: string }) => <Frame icon={<SearchX />} {...p} />;
export const ErrorState = (p: { title?: ReactNode; children?: ReactNode; action?: ReactNode; className?: string }) => (
  <Frame icon={<AlertTriangle />} tone="out" title={p.title ?? "Something went wrong"} {...p} />
);
export const UnavailableState = (p: { title: ReactNode; children?: ReactNode; action?: ReactNode; className?: string }) => (
  <Frame icon={<CircleDashed />} {...p} />
);
export const IntegrationPending = (p: { title?: ReactNode; children?: ReactNode; action?: ReactNode; className?: string }) => (
  <Frame icon={<PlugZap />} tone="initiative" title={p.title ?? "Integration pending"} {...p} />
);

export function Notice({ tone = "neutral", icon, title, children, className }: { tone?: "neutral" | "partial" | "out" | "initiative" | "verified"; icon?: ReactNode; title?: ReactNode; children: ReactNode; className?: string }) {
  const styles = {
    neutral: "border-border bg-surface-2 text-fg-2",
    partial: "border-partial/30 bg-partial/[0.06] text-fg-2",
    out: "border-out/30 bg-out/[0.06] text-fg-2",
    initiative: "border-initiative/30 bg-initiative/[0.06] text-fg-2",
    verified: "border-verified/30 bg-verified/[0.06] text-fg-2",
  }[tone];
  const ic = { neutral: "text-muted", partial: "text-partial", out: "text-out", initiative: "text-initiative", verified: "text-verified" }[tone];
  return (
    <div className={cn("flex gap-3 rounded-[18px] border px-4 py-3.5 text-[13px] leading-relaxed backdrop-blur-md", styles, className)}>
      {icon ? <div className={cn("mt-px shrink-0 [&_svg]:size-4", ic)}>{icon}</div> : null}
      <div className="min-w-0">
        {title ? <div className="mb-0.5 text-[14px] font-medium text-fg">{title}</div> : null}
        {children}
      </div>
    </div>
  );
}

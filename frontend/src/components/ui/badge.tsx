import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const badgeVariants = cva(
  "inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-2xs font-medium leading-4 [&_svg]:size-3",
  {
    variants: {
      tone: {
        neutral: "border-border bg-surface-3 text-fg-2",
        accent: "border-accent/30 bg-accent/10 text-accent",
        skill: "border-skill/30 bg-skill/10 text-skill",
        task: "border-task/30 bg-task/10 text-task",
        initiative: "border-initiative/30 bg-initiative/10 text-initiative",
        semantic: "border-semantic/30 bg-semantic/10 text-semantic",
        verified: "border-verified/30 bg-verified/10 text-verified",
        partial: "border-partial/30 bg-partial/10 text-partial",
        out: "border-out/30 bg-out/10 text-out",
        unavailable: "border-unavailable/35 bg-unavailable/10 text-muted",
        outline: "border-border-strong bg-transparent text-muted",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);
export type BadgeTone = NonNullable<VariantProps<typeof badgeVariants>["tone"]>;

export function Badge({ className, tone, ...p }: HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ tone }), className)} {...p} />;
}

export function Dot({ color, className }: { color: string; className?: string }) {
  return <span aria-hidden className={cn("inline-block size-2 shrink-0 rounded-full", className)} style={{ background: color }} />;
}

import { cn } from "@/lib/utils";

/** Mark: three linked nodes (task → skill), drawn on a soft indigo–violet tile. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={cn("size-7 shrink-0", className)} aria-hidden>
      <defs>
        <linearGradient id="wte-mark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--accent)" />
          <stop offset="1" stopColor="var(--accent-2)" />
        </linearGradient>
      </defs>
      <rect width="24" height="24" rx="7.5" fill="url(#wte-mark)" />
      <path d="M8.6 8.5 15.2 11.4M8.6 15.5 15.2 12.6" stroke="white" strokeOpacity="0.85" strokeWidth="1.3" strokeLinecap="round" />
      <circle cx="7.2" cy="7.9" r="1.9" fill="white" />
      <circle cx="7.2" cy="16.1" r="1.9" fill="white" />
      <circle cx="16.9" cy="12" r="2.4" fill="white" />
    </svg>
  );
}

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      {compact ? (
        <span className="sr-only">Workforce Taxonomy Engine</span>
      ) : (
        <span className="truncate text-[14px] font-semibold tracking-[-0.01em] text-fg">Workforce Taxonomy Engine</span>
      )}
    </div>
  );
}

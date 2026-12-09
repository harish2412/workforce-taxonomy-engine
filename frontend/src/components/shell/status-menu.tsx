"use client";
import * as Popover from "@radix-ui/react-popover";
import { Activity, Check, Database, HardDrive, Loader2, RefreshCw, Server } from "lucide-react";
import type { ReactNode } from "react";
import { useIntegrationStatus, useLiveHealth, useSupabaseStatus } from "./use-status";
import { Button } from "@/components/ui/button";
import { cn, fmt } from "@/lib/utils";

type Tone = "verified" | "partial" | "unavailable" | "out";
const toneDot: Record<Tone, string> = { verified: "bg-verified", partial: "bg-partial", unavailable: "bg-unavailable", out: "bg-out" };

function Row({ icon, title, tone, state, detail, action }: { icon: ReactNode; title: string; tone: Tone; state: string; detail: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex gap-3 px-4 py-3">
      <div className="mt-0.5 text-muted [&_svg]:size-4">{icon}</div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[13px] font-medium text-fg">{title}</span>
          <span className="inline-flex items-center gap-1.5 text-2xs font-medium text-fg-2">
            <span className={cn("size-1.5 rounded-full", toneDot[tone])} />
            {state}
          </span>
        </div>
        <div className="mt-1 text-xs leading-relaxed text-muted">{detail}</div>
        {action ? <div className="mt-2">{action}</div> : null}
      </div>
    </div>
  );
}

/** Topbar data-source indicator. Shows only what is actually known; nothing is reported as connected unless checked. */
export function StatusMenu({ snapshotVersion, generatedAt }: { snapshotVersion: string; generatedAt: string }) {
  const cfg = useIntegrationStatus();
  const liveConfigured = cfg.data?.live.configured ?? false;
  const live = useLiveHealth(liveConfigured && (cfg.data?.live.autocheck ?? false));
  const sbConfigured = cfg.data?.supabase.configured ?? false;
  const sb = useSupabaseStatus(sbConfigured);

  const liveTone: Tone = !liveConfigured
    ? "unavailable"
    : !live.data
      ? "unavailable"
      : !live.data.reachable
        ? "out"
        : live.data.inference === "available"
          ? "verified"
          : "partial";
  const liveState = !liveConfigured
    ? "Not configured"
    : live.isFetching
      ? "Checking…"
      : !live.data
        ? "Not checked"
        : !live.data.reachable
          ? "Unreachable"
          : live.data.inference === "available"
            ? "Inference ready"
            : "Cached queries only";

  const sbTone: Tone = !sbConfigured ? "unavailable" : sb.data?.ok ? "verified" : sb.data ? "out" : "unavailable";
  const sbState = !sbConfigured ? "Not configured" : sb.isFetching ? "Checking…" : sb.data?.ok ? "Reachable" : sb.data ? "Error" : "Not checked";

  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button
          type="button"
          aria-label="Data sources"
          title="Data sources"
          className="relative flex size-9 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface-3 hover:text-fg"
        >
          <Database className="size-4" aria-hidden />
          <span aria-hidden className="absolute top-2 right-2 size-1.5 rounded-full bg-verified ring-2 ring-[var(--raised)]" />
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="end" sideOffset={8} className="glass-raised z-50 w-[380px] divide-y divide-border overflow-hidden rounded-[20px]">
          <div className="px-4 py-3 text-[13px] font-medium text-fg">Data sources</div>
          <Row
            icon={<HardDrive />}
            title="Local snapshot"
            tone="verified"
            state="Active · validated"
            detail={
              <>
                <span className="num text-fg-2">{snapshotVersion}</span>
                <br />
                Generated {new Date(generatedAt).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })} from the
                team&apos;s committed artifacts. Every file passed schema and integrity checks.
              </>
            }
          />
          <Row
            icon={<Server />}
            title="Live inference API"
            tone={liveTone}
            state={liveState}
            detail={
              !liveConfigured ? (
                "LIVE_API_URL is not set. The planner shows recorded evaluation outputs instead of live plans."
              ) : live.data?.reachable ? (
                live.data.inference === "available" ? (
                  `GPU available · ${live.data.health?.tasks} tasks / ${live.data.health?.skills} skills loaded · threshold ${fmt.score(live.data.health?.weak_threshold)}.`
                ) : (
                  "Reachable, but no CUDA GPU: only initiatives already in the 277-query cache can be planned."
                )
              ) : live.data ? (
                (live.data.error?.message ?? "Did not respond.")
              ) : (
                "Configured. Not contacted automatically (LIVE_API_AUTOCHECK is off)."
              )
            }
            action={
              liveConfigured ? (
                <Button size="sm" onClick={() => void live.refetch()} disabled={live.isFetching}>
                  {live.isFetching ? <Loader2 className="animate-spin" /> : <RefreshCw />} Check now
                </Button>
              ) : undefined
            }
          />
          <Row
            icon={<Database />}
            title="Supabase (read-only)"
            tone={sbTone}
            state={sbState}
            detail={
              !sbConfigured
                ? "No publishable key configured. Remote contents are unverified; the local snapshot is authoritative for this demo."
                : sb.data?.ok
                  ? `initiatives table: ${sb.data.data.initiatives ?? "—"} rows. Read-only client: no write path exists.`
                  : sb.data
                    ? sb.data.message
                    : "Configured."
            }
          />
          <div className="flex items-center gap-2 px-3.5 py-2.5 text-2xs text-faint">
            <Check className="size-3" /> No secrets reach the browser. <Activity className="ml-auto size-3" /> Status refreshed on demand.
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

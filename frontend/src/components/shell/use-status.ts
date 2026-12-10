"use client";
import { useQuery } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";
import type { PublicIntegrationStatus } from "@/services/config";

export interface LiveHealthView {
  configured: boolean;
  reachable: boolean;
  inference: "available" | "cached-only" | "unavailable";
  health?: { ok: boolean; gpu: boolean; tasks: number; skills: number; weak_threshold: number };
  error?: { code: string; message: string };
}
export type SbStatusView =
  | { ok: true; data: { initiatives: number | null; meta: Record<string, string> } }
  | { ok: false; reason: string; message: string };

const noopSubscribe = () => () => {};
/** False while React hydrates server HTML, true afterwards (and immediately for components mounted on the client). */
function useHydrated() {
  return useSyncExternalStore(noopSubscribe, () => true, () => false);
}

export function useIntegrationStatus() {
  const q = useQuery({
    queryKey: ["integration-status"],
    queryFn: async ({ signal }) => (await (await fetch("/api/status", { signal })).json()) as PublicIntegrationStatus,
    staleTime: 5 * 60_000,
  });
  // The server always renders without this data. A component that hydrates after another one has already fetched it
  // would otherwise render different text than the server did, and React reports a hydration mismatch.
  const hydrated = useHydrated();
  return hydrated ? q : { ...q, data: undefined };
}

/** Live-API health. Never runs by itself unless LIVE_API_AUTOCHECK=true; otherwise only on an explicit refetch(). */
export function useLiveHealth(enabled: boolean) {
  return useQuery({
    queryKey: ["live-health"],
    queryFn: async ({ signal }) => (await (await fetch("/api/live/health", { signal })).json()) as LiveHealthView,
    enabled,
    staleTime: 60_000,
    retry: 0,
  });
}

export function useSupabaseStatus(enabled: boolean) {
  return useQuery({
    queryKey: ["supabase-status"],
    queryFn: async ({ signal }) => (await (await fetch("/api/supabase/status", { signal })).json()) as SbStatusView,
    enabled,
    staleTime: 5 * 60_000,
    retry: 0,
  });
}

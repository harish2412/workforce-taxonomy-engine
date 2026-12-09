"use client";
import { Badge } from "@/components/ui/badge";
import { useIntegrationStatus } from "./use-status";

/** Reflects the running server's configuration; says only "configured", never "connected", without a check. */
export function ProviderBadge({ provider }: { provider: "supabase" | "live" }) {
  const s = useIntegrationStatus();
  if (!s.data) return <Badge tone="outline">…</Badge>;
  const on = s.data[provider].configured;
  return <Badge tone={on ? "partial" : "unavailable"}>{on ? "configured · unverified" : "not configured"}</Badge>;
}

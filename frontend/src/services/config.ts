import "server-only";

/** Integration configuration read on the server. No value here is ever a secret: only publishable keys. */
export function integrationConfig() {
  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim() || null;
  const supabaseKey =
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim() || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY?.trim() || null;
  const liveUrl = process.env.LIVE_API_URL?.trim().replace(/\/+$/, "") || null;
  const timeout = Number(process.env.LIVE_API_TIMEOUT_MS ?? 60000);
  return {
    supabase: { configured: Boolean(supabaseUrl && supabaseKey), url: supabaseUrl, key: supabaseKey },
    live: {
      configured: Boolean(liveUrl),
      url: liveUrl,
      autocheck: process.env.LIVE_API_AUTOCHECK === "true",
      timeoutMs: Number.isFinite(timeout) && timeout > 0 ? timeout : 60000,
    },
  };
}

export interface PublicIntegrationStatus {
  supabase: { configured: boolean };
  live: { configured: boolean; autocheck: boolean };
}
export function publicIntegrationStatus(): PublicIntegrationStatus {
  const c = integrationConfig();
  return { supabase: { configured: c.supabase.configured }, live: { configured: c.live.configured, autocheck: c.live.autocheck } };
}

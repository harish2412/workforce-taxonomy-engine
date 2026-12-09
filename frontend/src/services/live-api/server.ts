import "server-only";
import { integrationConfig } from "../config";
import { fromLive, LiveHealth, LivePlanResponse, type CanonicalPlan } from "@/schemas/plan";

/** Typed client for the EXISTING FastAPI service (src/api.py). The API itself is never modified. */
export type LiveError =
  | { code: "not_configured"; message: string }
  | { code: "timeout"; message: string }
  | { code: "network"; message: string }
  | { code: "http"; status: number; message: string }
  | { code: "invalid_response"; message: string }
  | { code: "invalid_input"; message: string };

export type LiveResult<T> = { ok: true; data: T } | { ok: false; error: LiveError };

function combine(signal: AbortSignal | undefined, ms: number) {
  const t = AbortSignal.timeout(ms);
  return signal ? AbortSignal.any([signal, t]) : t;
}

async function call(path: string, init: RequestInit & { timeoutMs: number }): Promise<LiveResult<unknown>> {
  const cfg = integrationConfig().live;
  if (!cfg.url) return { ok: false, error: { code: "not_configured", message: "LIVE_API_URL is not set." } };
  try {
    const r = await fetch(`${cfg.url}${path}`, {
      ...init,
      signal: combine(init.signal ?? undefined, init.timeoutMs),
      cache: "no-store",
      headers: { "content-type": "application/json", ...(init.headers ?? {}) },
    });
    const body = await r.text();
    if (!r.ok) {
      let detail = body.slice(0, 300);
      try {
        const j = JSON.parse(body) as { detail?: unknown };
        if (typeof j.detail === "string") detail = j.detail;
      } catch {}
      const hint =
        r.status === 500
          ? " The service failed while answering. For text that is not in its query cache it needs Qwen3-Embedding-8B on a CUDA GPU (initiative_engine.py QueryEmbedder._load)."
          : "";
      return { ok: false, error: { code: "http", status: r.status, message: `${detail}${hint}` } };
    }
    try {
      return { ok: true, data: JSON.parse(body) };
    } catch {
      return { ok: false, error: { code: "invalid_response", message: "Response was not JSON." } };
    }
  } catch (e) {
    const name = (e as Error).name;
    if (name === "TimeoutError")
      return { ok: false, error: { code: "timeout", message: `No answer within ${init.timeoutMs / 1000}s.` } };
    if (name === "AbortError") return { ok: false, error: { code: "network", message: "Request cancelled." } };
    return { ok: false, error: { code: "network", message: `Could not reach the live API (${(e as Error).message}).` } };
  }
}

export async function liveHealth(signal?: AbortSignal): Promise<LiveResult<LiveHealth>> {
  const r = await call("/health", { method: "GET", signal, timeoutMs: 5000 });
  if (!r.ok) return r;
  const p = LiveHealth.safeParse(r.data);
  return p.success ? { ok: true, data: p.data } : { ok: false, error: { code: "invalid_response", message: "Unexpected /health shape." } };
}

/**
 * POST /plan. use_llm is always sent as false: the cached Supabase/evaluation results were produced with LLM
 * decomposition off (config.yaml llm.enabled: false), and true would trigger paid Anthropic calls upstream.
 */
export async function livePlan(initiative: string, signal?: AbortSignal): Promise<LiveResult<CanonicalPlan>> {
  const text = initiative.trim();
  if (text.length < 3 || text.length > 500)
    return { ok: false, error: { code: "invalid_input", message: "Initiative must be 3 to 500 characters." } };
  const r = await call("/plan", {
    method: "POST",
    body: JSON.stringify({ initiative: text, use_llm: false }),
    signal,
    timeoutMs: integrationConfig().live.timeoutMs,
  });
  if (!r.ok) return r;
  const p = LivePlanResponse.safeParse(r.data);
  if (!p.success)
    return { ok: false, error: { code: "invalid_response", message: `Unexpected /plan shape: ${p.error.issues[0]?.path.join(".")}` } };
  return { ok: true, data: fromLive(p.data) };
}

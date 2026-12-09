import { afterEach, beforeEach, vi } from "vitest";
import { FIXTURE_LIVE_PLAN } from "../fixtures/plans";

describe("live API client", () => {
  const env = { ...process.env };
  beforeEach(() => {
    vi.resetModules();
    process.env.LIVE_API_URL = "http://fixture.invalid/";
    process.env.LIVE_API_TIMEOUT_MS = "200";
  });
  afterEach(() => {
    process.env = { ...env };
    vi.unstubAllGlobals();
  });

  it("reports not_configured without making a request", async () => {
    delete process.env.LIVE_API_URL;
    const f = vi.fn();
    vi.stubGlobal("fetch", f);
    const { livePlan } = await import("@/services/live-api/server");
    const r = await livePlan("Migrate servers to the cloud");
    expect(r).toMatchObject({ ok: false, error: { code: "not_configured" } });
    expect(f).not.toHaveBeenCalled();
  });

  it("always sends use_llm:false and validates the response", async () => {
    const f = vi.fn(async () => new Response(JSON.stringify(FIXTURE_LIVE_PLAN), { status: 200 }));
    vi.stubGlobal("fetch", f);
    const { livePlan } = await import("@/services/live-api/server");
    const r = await livePlan("  Migrate servers to the cloud  ");
    expect(r.ok).toBe(true);
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://fixture.invalid/plan");
    expect(JSON.parse(String(init.body))).toEqual({ initiative: "Migrate servers to the cloud", use_llm: false });
  });

  it("explains a 500 as the GPU requirement", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "CUDA not available" }), { status: 500 })));
    const { livePlan } = await import("@/services/live-api/server");
    const r = await livePlan("New initiative text");
    expect(r.ok).toBe(false);
    if (!r.ok && r.error.code === "http") {
      expect(r.error.status).toBe(500);
      expect(r.error.message).toMatch(/CUDA GPU/);
    } else throw new Error("expected http error");
  });

  it("flags unexpected shapes and rejects invalid input", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ hello: 1 }), { status: 200 })));
    const { livePlan } = await import("@/services/live-api/server");
    expect(await livePlan("Valid initiative")).toMatchObject({ ok: false, error: { code: "invalid_response" } });
    expect(await livePlan("x")).toMatchObject({ ok: false, error: { code: "invalid_input" } });
  });

  it("times out", async () => {
    vi.stubGlobal("fetch", vi.fn((_u: string, init: RequestInit) => new Promise((_, rej) => init.signal?.addEventListener("abort", () => rej(init.signal!.reason)))));
    const { livePlan } = await import("@/services/live-api/server");
    expect(await livePlan("Slow initiative")).toMatchObject({ ok: false, error: { code: "timeout" } });
  });
});

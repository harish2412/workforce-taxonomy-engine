import { afterEach, vi } from "vitest";

describe("integration config", () => {
  const env = { ...process.env };
  afterEach(() => {
    process.env = { ...env };
    vi.resetModules();
  });
  it("exposes only booleans publicly and prefers the publishable key", async () => {
    process.env.NEXT_PUBLIC_SUPABASE_URL = "https://fixture.supabase.co";
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = "legacy-anon";
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_fixture";
    process.env.LIVE_API_URL = "http://gpu.example:8000";
    const { integrationConfig, publicIntegrationStatus } = await import("@/services/config");
    expect(integrationConfig().supabase.key).toBe("sb_publishable_fixture");
    const pub = JSON.stringify(publicIntegrationStatus());
    expect(pub).not.toMatch(/fixture|gpu\.example|sb_/);
    expect(publicIntegrationStatus()).toEqual({ supabase: { configured: true }, live: { configured: true, autocheck: false } });
  });
  it("is unconfigured by default", async () => {
    delete process.env.NEXT_PUBLIC_SUPABASE_URL;
    delete process.env.LIVE_API_URL;
    const { publicIntegrationStatus } = await import("@/services/config");
    expect(publicIntegrationStatus().supabase.configured).toBe(false);
    expect(publicIntegrationStatus().live.configured).toBe(false);
  });
});

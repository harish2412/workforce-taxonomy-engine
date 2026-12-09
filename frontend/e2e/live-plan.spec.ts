import { expect, test } from "@playwright/test";

/*
 * UI path for a configured live API. The browser-facing routes are stubbed with SYNTHETIC fixture data so the full-plan
 * view can be exercised without a GPU; nothing here is a real engine result.
 */
const FIXTURE_PLAN = {
  initiative: "FIXTURE live initiative",
  origin: "live-api",
  status: "supported",
  weakMatch: false,
  topTaskScore: 0.71,
  phrases: [],
  tasks: [
    { rank: 1, id: "OT011", name: "Deploy and maintain cloud and IT infrastructure", score: 0.71, evidence: [{ text: null, quote: "FIXTURE evidence quote", postingTitle: "Fixture posting", organisation: null, postingId: null, statementId: null, grounded: true, nPostings: null }] },
    { rank: 2, id: "OT002", name: "Plan sales strategy and drive revenue growth", score: 0.62, evidence: [] },
  ],
  skills: [{ rank: 1, id: 104, name: "Cloud Infrastructure & SaaS Migration", score: 0.5, direct: 0.3, viaTasks: 0.2, linkedTask: "Deploy and maintain cloud and IT infrastructure", linkedTaskId: "OT011", group: null, domain: null, evidence: [] }],
  seniority: { Junior: 0.2, Mid: 0.5, Senior: 0.3 },
};

test("configured live API: a full plan renders with genuine-looking structure from the response", async ({ page }) => {
  await page.route("**/api/status", (r) => r.fulfill({ json: { supabase: { configured: false }, live: { configured: true, autocheck: false } } }));
  let body: unknown = null;
  await page.route("**/api/live/plan", async (r) => {
    body = r.request().postDataJSON();
    await r.fulfill({ json: { ok: true, data: FIXTURE_PLAN } });
  });
  await page.goto("/planner");
  await expect(page.getByText("Live API configured")).toBeVisible();
  await page.getByLabel("Describe an initiative").fill("FIXTURE live initiative");
  await page.getByRole("button", { name: "Plan initiative" }).click();
  await expect(page.getByText("Live plan from the inference API")).toBeVisible();
  await expect(page.getByText("direct 0.300")).toBeVisible();
  await page.getByRole("button", { name: /Evidence · 1/ }).first().click();
  await expect(page.getByText("FIXTURE evidence quote")).toBeVisible();
  await page.keyboard.press("Escape");
  expect(body).toEqual({ initiative: "FIXTURE live initiative" });
});

test("configured live API: an upstream failure is shown as an error, not a plan", async ({ page }) => {
  await page.route("**/api/status", (r) => r.fulfill({ json: { supabase: { configured: false }, live: { configured: true, autocheck: false } } }));
  await page.route("**/api/live/plan", (r) => r.fulfill({ status: 502, json: { ok: false, error: { code: "http", status: 500, message: "FIXTURE: needs a CUDA GPU" } } }));
  await page.goto("/planner");
  await page.getByLabel("Describe an initiative").fill("Another new initiative");
  await page.getByRole("button", { name: "Plan initiative" }).click();
  await expect(page.getByText("The live API could not plan this initiative")).toBeVisible();
  await expect(page.getByText("FIXTURE: needs a CUDA GPU")).toBeVisible();
});

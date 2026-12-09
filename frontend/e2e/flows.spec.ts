import { expect, test } from "@playwright/test";
import { trackErrors } from "./helpers";

test("command palette searches and navigates", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("ControlOrMeta+k");
  const input = page.getByPlaceholder(/Search skills, tasks/);
  await expect(input).toBeVisible();
  await input.fill("clinical nursing");
  await expect(page.getByRole("option", { name: /Clinical Nursing & Patient Care/ }).first()).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/taxonomy\/skills\/0$/);
});

test("theme toggle switches between dark and light", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.getByRole("button", { name: "Toggle theme" }).click();
  await expect(page.locator("html")).toHaveClass(/light/);
});

test("data source menu reports the honest default state", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Data sources" }).click();
  await expect(page.getByText("Active · validated")).toBeVisible();
  await expect(page.getByText("Not configured")).toHaveCount(2);
  const status = await (await page.request.get("/api/status")).json();
  expect(status).toEqual({ supabase: { configured: false }, live: { configured: false, autocheck: false } });
});

test("planner shows a recorded gold-set output, labelled as partial", async ({ page }) => {
  const errors = trackErrors(page);
  await page.goto("/planner?example=G01");
  await expect(page.getByText("Recorded evaluation output — not a complete plan")).toBeVisible();
  await expect(page.getByText("Predicted Supported")).toBeVisible();
  await expect(page.getByRole("link", { name: "Plan and deliver clinical patient care" }).first()).toBeVisible();
  await expect(page.getByText("0.702").first()).toBeVisible();
  // evidence opens in the contextual drawer, with its caveat
  await page.getByRole("button", { name: /Evidence ·/ }).first().click();
  const drawer = page.getByRole("dialog", { name: "Supporting evidence" });
  await expect(drawer.getByText(/not evidence the engine selected/)).toBeVisible();
  await expect(drawer.getByRole("link", { name: "Open posting" }).first()).toBeVisible();
  expect(errors).toEqual([]);
});

test("planner suggestions show recorded outputs, and the full list is one click away", async ({ page }) => {
  await page.goto("/planner");
  await page.getByRole("button", { name: /Browse all 64/ }).click();
  const sheet = page.getByRole("dialog", { name: "Recorded initiatives" });
  await sheet.getByLabel("Filter initiatives").fill("handoff errors");
  await sheet.getByRole("button", { name: /Reduce handoff errors/ }).click();
  await expect(page).toHaveURL(/example=G01/);
  await expect(page.getByText("Recorded evaluation output — not a complete plan")).toBeVisible();
});

test("planner never fabricates a plan for new text", async ({ page }) => {
  const liveCalls: string[] = [];
  page.on("request", (r) => r.url().includes("/api/live/plan") && liveCalls.push(r.url()));
  await page.goto("/planner");
  await page.getByLabel("Describe an initiative").fill("Design a drone delivery network for rural pharmacies");
  await page.getByRole("button", { name: "Plan initiative" }).click();
  await expect(page.getByText("Live planning is integration-pending")).toBeVisible();
  await expect(page.getByText(/not a semantic or engine result/)).toBeVisible();
  expect(liveCalls).toEqual([]);
});

test("planner shows an honest pending state for a demo initiative with no recorded output", async ({ page }) => {
  await page.goto("/planner?example=D01");
  await expect(page.getByText("No recorded engine output for this initiative")).toBeVisible();
});

test("posting analyzer highlights evidence and links list ↔ text", async ({ page }) => {
  await page.goto("/postings/3884429684");
  const marks = page.locator("mark.hl");
  expect(await marks.count()).toBeGreaterThan(10);
  await page.getByRole("tab", { name: /Duties/ }).click();
  await page.getByRole("button", { name: /Conduct fundamental research on liquid surfaces/ }).click();
  await expect(page.locator('mark.hl[data-active="true"]').first()).toBeVisible();
  await page.getByLabel("Find in posting").fill("spectroscopy");
  await expect(page.getByText(/\d+ found/)).toBeVisible();
});

test("relationships: heatmap and pair inspector", async ({ page }) => {
  await page.goto("/insights?tab=relationships&view=pairs");
  await page.getByRole("row").nth(1).click();
  await expect(page.getByText("How the stored affinity is formed").first()).toBeVisible();
  await expect(page.getByText(/shared postings/).first()).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("tab", { name: /Heatmap/ }).click();
  await expect(page.locator("canvas").first()).toBeVisible();
});

test("taxonomy: search and the topic drawer", async ({ page }) => {
  await page.goto("/taxonomy");
  await page.getByLabel("Filter topics").fill("nursing");
  await page.getByRole("button", { name: /Clinical Nursing & Patient Care/ }).first().click();
  await expect(page).toHaveURL(/topic=0/);
  const drawer = page.getByRole("dialog", { name: "Skill topic" });
  await expect(drawer.getByRole("link", { name: /Open topic detail/ })).toBeVisible();
});

test("taxonomy: Skills | Tasks switch and hierarchy drill-down", async ({ page }) => {
  await page.goto("/taxonomy");
  const crumbs = page.getByRole("navigation", { name: "Hierarchy" });
  await page.getByRole("button", { name: /^Technology & Digital Tools/ }).click();
  await expect(page).toHaveURL(/domain=D/);
  await expect(crumbs.getByText("Technology & Digital Tools")).toBeVisible();
  await page.getByRole("button", { name: /^Software Engineering & DevOps/ }).click();
  await expect(page).toHaveURL(/group=/);
  await crumbs.getByRole("button", { name: "All domains" }).click();
  await expect(page).not.toHaveURL(/domain=/);
  await page.getByRole("radio", { name: "Tasks" }).click();
  await expect(page).toHaveURL(/side=tasks/);
  await expect(page.getByLabel("Filter topics")).toHaveAttribute("placeholder", /70 task topics/);
  await page.getByRole("radio", { name: /Table/ }).click();
  await expect(page.getByRole("row").nth(1)).toBeVisible();
});

test("insights: tabs switch views and seniority stays one click away", async ({ page }) => {
  const errors = trackErrors(page);
  await page.goto("/insights");
  await expect(page.getByRole("img", { name: /UMAP 2d projection/ })).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "Insight views" });
  await tabs.getByRole("link", { name: "Workforce" }).click();
  await expect(page).toHaveURL(/tab=workforce/);
  await expect(page.getByText("Job families")).toBeVisible();
  const sen = page.locator("details#seniority");
  await expect(sen).not.toHaveAttribute("open", "");
  await sen.locator("> summary").click();
  await expect(sen.getByText("Junior vs senior, skills only")).toBeVisible();
  expect(errors).toEqual([]);
});

test("evaluation: details are collapsed until requested", async ({ page }) => {
  await page.goto("/evaluation");
  await expect(page.getByRole("heading", { name: "Methodology" })).toBeVisible();
  await expect(page.getByText("Known limitations")).toBeVisible();
  const d = page.locator("details.glass", { hasText: "Full clustering comparison" });
  await expect(d.getByRole("table")).toBeHidden();
  await d.locator("> summary").click();
  await expect(d.getByRole("table").first()).toBeVisible();
});

test("presentation: keyboard navigation and scene 7 skipped by default", async ({ page }) => {
  await page.goto("/present");
  const tabs = page.getByRole("tab");
  await expect(tabs).toHaveCount(9);
  await expect(page.getByRole("tab", { name: /Scene 7/ })).toHaveCount(0);
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/grounded in a posting/);
  await page.goto("/present?seq=5");
  await expect(page.getByRole("tab")).toHaveCount(7);
  await page.goto("/present?planning=1");
  await expect(page.getByRole("tab")).toHaveCount(10);
});

import { expect, test } from "@playwright/test";
import { trackErrors } from "./helpers";

const PAGES: [string, RegExp][] = [
  ["/", /Understand Work\.\s*Discover Skills\./],
  ["/planner", /Initiative Planner/],
  ["/taxonomy", /Taxonomy Explorer/],
  ["/taxonomy?side=tasks", /Taxonomy Explorer/],
  ["/taxonomy/skills/0", /Clinical Nursing & Patient Care/],
  ["/taxonomy/tasks/OT002", /Plan sales strategy/],
  ["/insights", /Insights/],
  ["/insights?tab=relationships", /Insights/],
  ["/insights?tab=workforce", /Insights/],
  ["/postings", /Job posting analyzer/i],
  ["/evaluation", /Evaluation/],
];

for (const [path, heading] of PAGES) {
  test(`${path} renders without errors`, async ({ page }) => {
    const errors = trackErrors(page);
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
    await page.waitForLoadState("networkidle");
    expect(errors).toEqual([]);
  });
}

test("primary navigation has exactly five destinations", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Primary" });
  await expect(nav.getByRole("link")).toHaveCount(5);
  for (const name of ["Home", "Initiative Planner", "Taxonomy Explorer", "Insights", "Evaluation"]) await expect(nav.getByRole("link", { name, exact: true })).toBeVisible();
  await nav.getByRole("link", { name: "Evaluation" }).click();
  await expect(page).toHaveURL(/\/evaluation$/);
  await expect(nav.getByRole("link", { name: "Evaluation" })).toHaveAttribute("aria-current", "page");
});

const REDIRECTS: [string, RegExp][] = [
  ["/overview", /\/$/],
  ["/taxonomy/skills?domain=D1", /\/taxonomy\?.*side=skills/],
  ["/taxonomy/tasks", /\/taxonomy\?side=tasks$/],
  ["/explorer", /\/insights\?tab=semantic$/],
  ["/relationships?view=pairs", /\/insights\?.*tab=relationships/],
  ["/workforce", /\/insights\?tab=workforce$/],
  ["/seniority", /\/insights\?tab=workforce&seniority=1$/],
  ["/methodology", /\/evaluation#methodology$/],
];
for (const [from, to] of REDIRECTS) {
  test(`old route ${from} lands on its new home`, async ({ page }) => {
    await page.goto(from);
    await expect(page).toHaveURL(to);
  });
}

test("unknown records return 404", async ({ page }) => {
  expect((await page.goto("/taxonomy/tasks/OT999"))?.status()).toBe(404);
  expect((await page.goto("/postings/1"))?.status()).toBe(404);
});

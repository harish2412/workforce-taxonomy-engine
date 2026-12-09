import { expect, test } from "@playwright/test";

test("mobile: navigation drawer opens and routes", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("dialog").getByRole("link", { name: "Evaluation" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/Evaluation/);
});

test("mobile: no horizontal overflow on the home page", async ({ page }) => {
  await page.goto("/");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

for (const path of ["/planner?example=G01", "/taxonomy", "/insights", "/evaluation"]) {
  test(`mobile: no horizontal overflow on ${path}`, async ({ page }) => {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(1);
  });
}

import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES = ["/", "/planner", "/planner?example=G01", "/taxonomy", "/taxonomy?side=tasks&view=table", "/taxonomy/tasks/OT002", "/insights", "/insights?tab=relationships&view=pairs", "/insights?tab=workforce&seniority=1", "/postings/3884429684", "/evaluation", "/present"];

for (const theme of ["dark", "light"] as const) {
  for (const path of PAGES) {
    test(`a11y (${theme}) ${path}`, async ({ page }) => {
      await page.addInitScript((t) => localStorage.setItem("theme", t), theme);
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const r = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        // canvas charts are exposed through role="img" + aria-label on their container
        .exclude("canvas")
        .analyze();
      const serious = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
      expect(serious.map((v) => `${v.id}: ${v.nodes.length} × ${v.nodes[0]?.target.join(" ")} — ${v.help}`)).toEqual([]);
    });
  }
}

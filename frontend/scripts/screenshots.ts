/**
 * Visual review: captures each route in dark and light themes into frontend/review/.
 * Usage: BASE_URL=http://localhost:3000 npx tsx scripts/screenshots.ts [route ...]
 */
import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const OUT = process.env.OUT ?? path.join(import.meta.dirname, "..", "review");
const DEFAULT = [
  "/",
  "/planner",
  "/planner?example=G01",
  "/taxonomy",
  "/taxonomy?side=tasks",
  "/taxonomy/skills/0",
  "/insights",
  "/insights?tab=relationships",
  "/insights?tab=workforce",
  "/evaluation",
  "/postings/3884429684",
  "/present",
];
const routes = process.argv.slice(2).length ? process.argv.slice(2) : DEFAULT;
const themes = (process.env.THEMES ?? "dark,light").split(",");
const width = Number(process.env.WIDTH ?? 1440);
const height = Number(process.env.HEIGHT ?? 900);

// Uses the locally installed Google Chrome (no browser download needed); override with PW_CHANNEL.
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "chrome" });
await mkdir(OUT, { recursive: true });
for (const theme of themes) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, colorScheme: theme as "dark" | "light" });
  await ctx.addInitScript((t) => localStorage.setItem("theme", t), theme);
  const page = await ctx.newPage();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  for (const r of routes) {
    errors.length = 0;
    await page.goto(`${BASE}${r}`, { waitUntil: "networkidle" });
    await page.waitForTimeout(Number(process.env.WAIT ?? 1200));
    const name = `${r.replace(/^\//, "").replace(/[/?&=]/g, "_") || "home"}.${theme}${width < 900 ? ".mobile" : ""}${width >= 1800 ? ".1080p" : ""}.png`;
    await page.screenshot({ path: path.join(OUT, name), fullPage: process.env.FULL === "1" });
    console.log(`${theme} ${r} -> review/${name}${errors.length ? `  ERRORS: ${errors.join(" | ").slice(0, 400)}` : ""}`);
  }
  await ctx.close();
}
await browser.close();

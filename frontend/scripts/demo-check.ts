/*
 * npm run demo:check — pre-demo readiness check. Read-only: it never writes files or calls a model.
 *   1. snapshot files validate and pass integrity checks
 *   2. a production build exists
 *   3. the client bundle contains no secret-looking strings
 *   4. integration configuration (booleans only)
 *   5. if a server is running (DEMO_URL, default http://localhost:3000), key routes answer 200
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { SNAPSHOT_FILES, type SnapshotKey } from "../src/lib/data/registry";
import { checkIntegrity } from "../src/lib/data/integrity";
import { readSnapshot } from "./read-snapshot";

const ROOT = path.join(import.meta.dirname, "..");
let fail = 0;
let warn = 0;
const ok = (m: string) => console.log(`  ok    ${m}`);
const bad = (m: string) => (fail++, console.log(`  FAIL  ${m}`));
const note = (m: string) => (warn++, console.log(`  warn  ${m}`));

console.log("\n1. Snapshot");
for (const k of Object.keys(SNAPSHOT_FILES) as SnapshotKey[]) {
  try {
    readSnapshot(k);
    ok(SNAPSHOT_FILES[k].file);
  } catch (e) {
    if (SNAPSHOT_FILES[k].required) bad((e as Error).message);
    else note(`${SNAPSHOT_FILES[k].file}: ${(e as Error).message} (optional)`);
  }
}
try {
  const issues = checkIntegrity({
    skills: readSnapshot("skills"), tasks: readSnapshot("tasks"), relationships: readSnapshot("relationships"),
    skillStatements: readSnapshot("skillStatements"), taskStatements: readSnapshot("taskStatements"),
    postingsIndex: readSnapshot("postingsIndex"), initiatives: readSnapshot("initiatives"), manifest: readSnapshot("manifest"),
  });
  const errs = issues.filter((i) => i.level === "error");
  if (errs.length) errs.forEach((i) => bad(i.message));
  else ok(`integrity checks (${issues.length} warning${issues.length === 1 ? "" : "s"})`);
  issues.filter((i) => i.level === "warning").forEach((i) => note(i.message));
  const m = readSnapshot("manifest");
  ok(`snapshot ${m.snapshotVersion}, generated ${m.generatedAt}`);
} catch (e) {
  bad(`integrity: ${(e as Error).message}`);
}

console.log("\n2. Production build");
const buildId = path.join(ROOT, ".next", "BUILD_ID");
if (existsSync(buildId)) ok(`.next/BUILD_ID ${readFileSync(buildId, "utf8").trim()} (${new Date(statSync(buildId).mtime).toISOString()})`);
else bad("no production build — run `npm run build`");

console.log("\n3. Client bundle secret scan");
const PATTERNS: [string, RegExp][] = [
  ["Supabase service-role JWT", /service_role/],
  ["Supabase secret key", /sb_secret_[A-Za-z0-9]/],
  ["Anthropic key", /sk-ant-[A-Za-z0-9]/],
  ["Google API key", /AIza[0-9A-Za-z_-]{30,}/],
  ["OpenAI-style key", /\bsk-[A-Za-z0-9]{32,}/],
];
const live = process.env.LIVE_API_URL?.trim();
if (live) PATTERNS.push(["LIVE_API_URL value", new RegExp(live.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))]);
const staticDir = path.join(ROOT, ".next", "static");
if (existsSync(staticDir)) {
  const files: string[] = [];
  const walk = (d: string) => readdirSync(d).forEach((f) => (statSync(path.join(d, f)).isDirectory() ? walk(path.join(d, f)) : f.endsWith(".js") && files.push(path.join(d, f))));
  walk(staticDir);
  let hits = 0;
  for (const f of files) {
    const s = readFileSync(f, "utf8");
    for (const [label, re] of PATTERNS)
      if (re.test(s)) {
        hits++;
        bad(`${label} pattern in ${path.relative(ROOT, f)}`);
      }
  }
  if (!hits) ok(`${files.length} client chunks scanned, no secret patterns`);
} else note("no .next/static to scan");

console.log("\n4. Integrations (configuration only)");
const sb = Boolean(process.env.NEXT_PUBLIC_SUPABASE_URL && (process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY));
console.log(`  info  Supabase: ${sb ? "configured (read-only client; contents unverified)" : "not configured — local snapshot is authoritative"}`);
console.log(`  info  Live API: ${live ? "configured — planner will POST /plan with use_llm:false on demand" : "not configured — planner shows recorded outputs / integration-pending"}`);

console.log("\n5. Running server");
const base = (process.env.DEMO_URL ?? "http://localhost:3000").replace(/\/$/, "");
const routes = ["/", "/planner?example=G01", "/taxonomy", "/insights", "/insights?tab=relationships", "/insights?tab=workforce", "/postings/3884429684", "/evaluation", "/present", "/api/status", "/api/search-index"];
try {
  await fetch(`${base}/api/status`, { signal: AbortSignal.timeout(2500) });
  for (const r of routes) {
    const t0 = performance.now();
    const res = await fetch(`${base}${r}`, { signal: AbortSignal.timeout(15000) });
    const ms = Math.round(performance.now() - t0);
    if (res.ok) ok(`${r} ${res.status} ${ms} ms`);
    else bad(`${r} ${res.status}`);
  }
} catch {
  note(`no server at ${base} — start one with \`npm run start\` (or set DEMO_URL) to check routes`);
}

console.log(`\n${fail ? "NOT READY" : "READY"} — ${fail} failure(s), ${warn} warning(s)\n`);
process.exit(fail ? 1 : 0);

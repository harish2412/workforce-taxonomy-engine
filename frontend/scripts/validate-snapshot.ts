/* npm run data:validate — schema-validates every snapshot file and runs cross-file integrity checks. */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { SNAPSHOT_FILES, type SnapshotKey } from "../src/lib/data/registry";
import { checkIntegrity } from "../src/lib/data/integrity";
import { PostingDetail } from "../src/schemas/snapshot";
import { DATA_DIR, readSnapshot } from "./read-snapshot";

let failed = false;
for (const key of Object.keys(SNAPSHOT_FILES) as SnapshotKey[]) {
  const spec = SNAPSHOT_FILES[key];
  if (!existsSync(path.join(DATA_DIR, spec.file))) {
    console.log(`${spec.required ? "FAIL" : "skip"}  ${spec.file} missing`);
    failed ||= spec.required;
    continue;
  }
  try {
    readSnapshot(key);
    console.log(`ok    ${spec.file}`);
  } catch (e) {
    console.log(`FAIL  ${(e as Error).message}`);
    failed = true;
  }
}
const dir = path.join(DATA_DIR, "postings");
let bad = 0, spanErr = 0, n = 0;
for (const f of readdirSync(dir)) {
  n++;
  const r = PostingDetail.safeParse(JSON.parse(readFileSync(path.join(dir, f), "utf8")));
  if (!r.success) { bad++; continue; }
  for (const t of r.data.tasks) if (t.span && r.data.description.slice(t.span[0], t.span[1]) !== t.quote) spanErr++;
  for (const s of r.data.skills) if (s.span && r.data.description.slice(s.span[0], s.span[1]) !== s.quote) spanErr++;
}
console.log(`${bad ? "FAIL" : "ok  "}  postings/*.json (${n} files, ${bad} invalid, ${spanErr} evidence spans not matching text)`);
failed ||= bad > 0 || spanErr > 0;

const issues = checkIntegrity({
  skills: readSnapshot("skills"), tasks: readSnapshot("tasks"), relationships: readSnapshot("relationships"),
  skillStatements: readSnapshot("skillStatements"), taskStatements: readSnapshot("taskStatements"),
  postingsIndex: readSnapshot("postingsIndex"), initiatives: readSnapshot("initiatives"), manifest: readSnapshot("manifest"),
});
for (const i of issues) console.log(`${i.level === "error" ? "FAIL" : "warn"}  ${i.message}`);
failed ||= issues.some((i) => i.level === "error");
console.log(failed ? "\nSnapshot validation FAILED" : "\nSnapshot valid");
process.exit(failed ? 1 : 0);

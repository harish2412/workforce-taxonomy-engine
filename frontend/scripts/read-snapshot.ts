import { readFileSync, existsSync } from "node:fs";
import path from "node:path";
import { SNAPSHOT_FILES, type SnapshotKey, type SnapshotData } from "../src/lib/data/registry";

export const DATA_DIR = path.join(import.meta.dirname, "..", "public", "data");

export function readSnapshot<K extends SnapshotKey>(key: K): SnapshotData<K> {
  const spec = SNAPSHOT_FILES[key];
  const p = path.join(DATA_DIR, spec.file);
  if (!existsSync(p)) throw new Error(`missing ${spec.file}`);
  const res = spec.schema.safeParse(JSON.parse(readFileSync(p, "utf8")));
  if (!res.success) throw new Error(`${spec.file}: ${res.error.issues.slice(0, 3).map((i) => `${i.path.join(".")}: ${i.message}`).join("; ")}`);
  return res.data as SnapshotData<K>;
}

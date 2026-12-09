import "server-only";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { cache } from "react";
import { SNAPSHOT_FILES, type SnapshotData, type SnapshotKey } from "./registry";

/** Provider A (default): the validated local snapshot in public/data, read on the server. */
const DATA_DIR = path.join(process.cwd(), "public", "data");

export class SnapshotError extends Error {
  constructor(
    public file: string,
    message: string,
  ) {
    super(message);
  }
}

export const loadSnapshot = cache(async <K extends SnapshotKey>(key: K): Promise<SnapshotData<K>> => {
  const spec = SNAPSHOT_FILES[key];
  let raw: string;
  try {
    raw = await readFile(path.join(DATA_DIR, spec.file), "utf8");
  } catch {
    throw new SnapshotError(spec.file, `Snapshot file ${spec.file} is missing. Run \`npm run data:prepare\`.`);
  }
  const res = spec.schema.safeParse(JSON.parse(raw));
  if (!res.success)
    throw new SnapshotError(spec.file, `Snapshot file ${spec.file} failed validation: ${res.error.issues[0]?.message}`);
  return res.data as SnapshotData<K>;
});

export async function loadOptionalSnapshot<K extends SnapshotKey>(key: K): Promise<SnapshotData<K> | null> {
  try {
    return await loadSnapshot(key);
  } catch {
    return null;
  }
}

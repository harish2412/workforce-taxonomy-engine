"use client";
import { useQuery } from "@tanstack/react-query";
import type { z } from "zod";
import { SNAPSHOT_FILES, type SnapshotData, type SnapshotKey } from "./registry";
import { PostingDetail } from "@/schemas/snapshot";

/** Client-side lazy loading of the larger snapshot files (same validation as the server loader). */
async function fetchValidated<T>(url: string, schema: z.ZodType<T>, signal?: AbortSignal): Promise<T> {
  const r = await fetch(url, { signal });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  const res = schema.safeParse(await r.json());
  if (!res.success) throw new Error(`${url} failed validation: ${res.error.issues[0]?.message}`);
  return res.data;
}

export function useSnapshot<K extends SnapshotKey>(key: K, enabled = true) {
  const spec = SNAPSHOT_FILES[key];
  return useQuery({
    queryKey: ["snapshot", key],
    queryFn: ({ signal }) =>
      fetchValidated(`/data/${spec.file}`, spec.schema as unknown as z.ZodType<SnapshotData<K>>, signal),
    staleTime: Infinity,
    gcTime: Infinity,
    enabled,
  });
}

export function usePosting(jobId: number | null) {
  return useQuery({
    queryKey: ["posting", jobId],
    queryFn: ({ signal }) => fetchValidated(`/data/postings/${jobId}.json`, PostingDetail, signal),
    enabled: jobId !== null && Number.isSafeInteger(jobId),
    staleTime: Infinity,
  });
}

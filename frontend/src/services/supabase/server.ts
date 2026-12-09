import "server-only";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { integrationConfig } from "../config";
import { fromSupabase, SupabaseInitiativeRow, type CanonicalPlan } from "@/schemas/plan";

/**
 * Optional read-only Supabase provider (schema: supabase/schema.sql, 20 tables, RLS "public read").
 * Only SELECT queries are issued; there is no code path that inserts, updates or deletes.
 */
let client: SupabaseClient | null = null;
function db(): SupabaseClient | null {
  const c = integrationConfig().supabase;
  if (!c.url || !c.key) return null;
  client ??= createClient(c.url, c.key, { auth: { persistSession: false, autoRefreshToken: false } });
  return client;
}

export type SbResult<T> = { ok: true; data: T } | { ok: false; reason: "not_configured" | "error" | "not_found" | "invalid"; message: string };

export async function supabaseStatus(): Promise<SbResult<{ initiatives: number | null; meta: Record<string, string> }>> {
  const d = db();
  if (!d) return { ok: false, reason: "not_configured", message: "NEXT_PUBLIC_SUPABASE_URL / publishable key not set." };
  const [cnt, meta] = await Promise.all([
    d.from("initiatives").select("id", { count: "exact", head: true }),
    d.from("meta").select("key,value"),
  ]);
  if (cnt.error) return { ok: false, reason: "error", message: cnt.error.message };
  const m: Record<string, string> = {};
  for (const r of (meta.data ?? []) as { key: string; value: string }[]) m[r.key] = r.value;
  return { ok: true, data: { initiatives: cnt.count, meta: m } };
}

export async function supabaseInitiative(text: string): Promise<SbResult<CanonicalPlan>> {
  const d = db();
  if (!d) return { ok: false, reason: "not_configured", message: "Supabase is not configured." };
  const { data, error } = await d.from("initiatives").select("*").eq("initiative", text).limit(1);
  if (error) return { ok: false, reason: "error", message: error.message };
  if (!data?.length) return { ok: false, reason: "not_found", message: "No row for this initiative in `initiatives`." };
  const p = SupabaseInitiativeRow.safeParse(data[0]);
  if (!p.success) return { ok: false, reason: "invalid", message: `Row failed validation at ${p.error.issues[0]?.path.join(".")}` };
  return { ok: true, data: fromSupabase(p.data) };
}

import { NextResponse } from "next/server";
import { supabaseStatus } from "@/services/supabase/server";

export const dynamic = "force-dynamic";
export async function GET() {
  try {
    return NextResponse.json(await supabaseStatus());
  } catch (e) {
    return NextResponse.json({ ok: false, reason: "error", message: (e as Error).message });
  }
}

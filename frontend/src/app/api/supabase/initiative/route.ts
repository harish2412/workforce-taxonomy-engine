import { NextResponse } from "next/server";
import { supabaseInitiative } from "@/services/supabase/server";

export const dynamic = "force-dynamic";
export async function GET(req: Request) {
  const text = new URL(req.url).searchParams.get("text")?.trim() ?? "";
  if (text.length < 3 || text.length > 500)
    return NextResponse.json({ ok: false, reason: "invalid", message: "text must be 3–500 characters" }, { status: 400 });
  try {
    return NextResponse.json(await supabaseInitiative(text));
  } catch (e) {
    return NextResponse.json({ ok: false, reason: "error", message: (e as Error).message });
  }
}

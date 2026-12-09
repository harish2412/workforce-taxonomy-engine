import { NextResponse } from "next/server";
import { z } from "zod";
import { livePlan } from "@/services/live-api/server";

export const dynamic = "force-dynamic";
const Body = z.object({ initiative: z.string().min(3).max(500) });

export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ ok: false, error: { code: "invalid_input", message: "Body must be JSON." } }, { status: 400 });
  }
  const p = Body.safeParse(body);
  if (!p.success)
    return NextResponse.json({ ok: false, error: { code: "invalid_input", message: "initiative must be 3–500 characters." } }, { status: 400 });
  const r = await livePlan(p.data.initiative, req.signal);
  return NextResponse.json(r, { status: r.ok ? 200 : 502 });
}

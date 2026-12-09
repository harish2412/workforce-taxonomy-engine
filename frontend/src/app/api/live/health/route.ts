import { NextResponse } from "next/server";
import { liveHealth } from "@/services/live-api/server";
import { integrationConfig } from "@/services/config";

export const dynamic = "force-dynamic";

/** Frontend-owned adapter over GET {LIVE_API_URL}/health. A 200 from /health does NOT mean new text can be embedded:
 *  inference for uncached text additionally needs `gpu: true` (CUDA). */
export async function GET(req: Request) {
  if (!integrationConfig().live.configured) return NextResponse.json({ configured: false, reachable: false, inference: "unavailable" });
  const r = await liveHealth(req.signal);
  if (!r.ok) return NextResponse.json({ configured: true, reachable: false, inference: "unavailable", error: r.error });
  return NextResponse.json({
    configured: true,
    reachable: true,
    inference: r.data.gpu ? "available" : "cached-only",
    health: r.data,
  });
}

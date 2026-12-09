import { NextResponse } from "next/server";
import { publicIntegrationStatus } from "@/services/config";

export const dynamic = "force-dynamic";
/** Which optional providers are configured. Reports booleans only: no URL or key ever leaves the server. */
export async function GET() {
  return NextResponse.json(publicIntegrationStatus());
}

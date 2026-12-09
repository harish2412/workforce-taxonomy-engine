import { NextResponse } from "next/server";
import { buildSearchIndex } from "@/lib/data/search-index";

export const dynamic = "force-static";
export async function GET() {
  return NextResponse.json(await buildSearchIndex());
}

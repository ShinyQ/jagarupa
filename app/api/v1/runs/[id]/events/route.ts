import { NextResponse } from "next/server";

import { proxyToBackend } from "@/lib/bff";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

/** The api closes the stream at about 200 s; 210 s leaves room for the close. */
const STREAM_TIMEOUT_MS = 210_000;

/** Resumable SSE for one run of the active tenant (the api checks ownership). */
export async function GET(
  request: Request,
  ctx: { params: Promise<{ id: string }> },
) {
  const { id } = await ctx.params;
  if (!RUN_ID_PATTERN.test(id)) {
    return NextResponse.json(
      { error: { code: "NOT_FOUND", message: "Run not found" } },
      { status: 404 },
    );
  }
  return proxyToBackend(request, `/api/v1/runs/${id}/events`, {
    method: "GET",
    responseMode: "stream",
    timeoutMs: STREAM_TIMEOUT_MS,
    label: "Run events",
  });
}

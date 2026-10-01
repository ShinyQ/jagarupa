import { NextResponse } from "next/server";

import { platformOpsRouteGuard } from "@/lib/auth/ops";
import { proxyToBackend } from "@/lib/bff";
import { EVAL_RUN_ID_PATTERN } from "@/lib/types/eval";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

/** The api closes the stream at about 200 s; 210 s leaves room for the close. */
const STREAM_TIMEOUT_MS = 210_000;

/** Resumable SSE progress of one eval run, operators only (FR-016). */
export async function GET(
  request: Request,
  ctx: { params: Promise<{ id: string }> },
) {
  const denied = await platformOpsRouteGuard();
  if (denied) return denied;
  const { id } = await ctx.params;
  if (!EVAL_RUN_ID_PATTERN.test(id)) {
    return NextResponse.json(
      { error: { code: "EVAL_RUN_NOT_FOUND", message: "Eval run not found" } },
      { status: 404 },
    );
  }
  return proxyToBackend(request, `/api/v1/ops/eval/runs/${id}/events`, {
    method: "GET",
    responseMode: "stream",
    timeoutMs: STREAM_TIMEOUT_MS,
    label: "Eval run events",
  });
}

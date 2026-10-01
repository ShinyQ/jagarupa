import { NextResponse } from "next/server";

import { platformOpsRouteGuard } from "@/lib/auth/ops";
import { enforceSameOrigin } from "@/lib/auth/request-security";
import { proxyToBackend } from "@/lib/bff";
import { CALIBRATION_SET_ID_PATTERN } from "@/lib/types/eval";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const UPLOAD_TIMEOUT_MS = 60_000;
const MAX_BODY_BYTES = 10 * 1024 * 1024 + 64 * 1024;

function error(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

/**
 * Streams one calibration photo with its consent attestation (multipart) to
 * the api (FR-062). Transport only; the api refuses images without consent.
 */
export async function POST(
  request: Request,
  ctx: { params: Promise<{ setId: string }> },
) {
  const blocked = enforceSameOrigin(request);
  if (blocked) return blocked;
  const denied = await platformOpsRouteGuard();
  if (denied) return denied;

  const { setId } = await ctx.params;
  if (!CALIBRATION_SET_ID_PATTERN.test(setId)) {
    return error(404, "NOT_FOUND", "Calibration set not found");
  }
  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().startsWith("multipart/form-data")) {
    return error(422, "VALIDATION_ERROR", "Multipart body required");
  }
  const length = Number(request.headers.get("content-length") ?? "0");
  if (length > MAX_BODY_BYTES) {
    return error(413, "STIMULUS_TOO_LARGE", "File too large");
  }
  if (!request.body) return error(422, "VALIDATION_ERROR", "Empty upload");

  return proxyToBackend(request, `/api/v1/ops/calibration/sets/${setId}/images`, {
    method: "POST",
    headers: { "Content-Type": contentType },
    requestMode: "stream",
    responseMode: "json",
    timeoutMs: UPLOAD_TIMEOUT_MS,
    label: "Calibration upload",
  });
}

import { NextResponse } from "next/server";

import { platformOpsRouteGuard } from "@/lib/auth/ops";
import { enforceSameOrigin } from "@/lib/auth/request-security";
import { proxyToBackend } from "@/lib/bff";
import { STUDY_BRIEF_ID_PATTERN, STUDY_ID_PATTERN } from "@/lib/types/eval";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const UPLOAD_TIMEOUT_MS = 60_000;
/** 10 MB file plus multipart framing. */
const MAX_BODY_BYTES = 10 * 1024 * 1024 + 64 * 1024;

function error(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

/**
 * Streams one Canva arm image (multipart, JPEG) to the api (FR-051). A Route
 * Handler because Server Action bodies are capped at 1 MB. Transport only;
 * the api normalizes and strips the image (FR-052).
 */
export async function PUT(
  request: Request,
  ctx: { params: Promise<{ id: string; briefId: string }> },
) {
  const blocked = enforceSameOrigin(request);
  if (blocked) return blocked;
  const denied = await platformOpsRouteGuard();
  if (denied) return denied;

  const { id, briefId } = await ctx.params;
  if (!STUDY_ID_PATTERN.test(id) || !STUDY_BRIEF_ID_PATTERN.test(briefId)) {
    return error(404, "NOT_FOUND", "Upload target not found");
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

  return proxyToBackend(request, `/api/v1/ops/studies/${id}/canva/${briefId}`, {
    method: "PUT",
    headers: { "Content-Type": contentType },
    requestMode: "stream",
    responseMode: "json",
    timeoutMs: UPLOAD_TIMEOUT_MS,
    label: "Study Canva upload",
  });
}

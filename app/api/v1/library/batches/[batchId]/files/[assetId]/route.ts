import { NextResponse } from "next/server";

import {
  LIBRARY_ASSET_ID_PATTERN,
  LIBRARY_BATCH_ID_PATTERN,
  LIBRARY_MIMES,
} from "@/lib/actions/library/library.types";
import { enforceSameOrigin } from "@/lib/auth/request-security";
import { proxyToBackend } from "@/lib/bff";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const UPLOAD_TIMEOUT_MS = 60_000;

function error(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

/**
 * Streams one declared library file to the api (research R1 step 2). The only
 * library Route Handler: a URL is required for a streamed body with upload
 * progress. Transport only; the api re-hashes, sniffs and stores the bytes.
 */
export async function PUT(
  request: Request,
  ctx: { params: Promise<{ batchId: string; assetId: string }> },
) {
  const blocked = enforceSameOrigin(request);
  if (blocked) return blocked;

  const { batchId, assetId } = await ctx.params;
  if (
    !LIBRARY_BATCH_ID_PATTERN.test(batchId) ||
    !LIBRARY_ASSET_ID_PATTERN.test(assetId)
  ) {
    return error(404, "NOT_FOUND", "Upload target not found");
  }

  const contentType = (request.headers.get("content-type") ?? "")
    .split(";")[0]
    .trim()
    .toLowerCase();
  if (!(LIBRARY_MIMES as readonly string[]).includes(contentType)) {
    return error(415, "LIBRARY_UNSUPPORTED_TYPE", "Unsupported file type");
  }
  if (!request.body) {
    return error(422, "VALIDATION_ERROR", "Empty upload");
  }

  return proxyToBackend(
    request,
    `/api/v1/library/batches/${batchId}/files/${assetId}`,
    {
      method: "PUT",
      headers: { "Content-Type": contentType },
      requestMode: "stream",
      responseMode: "json",
      timeoutMs: UPLOAD_TIMEOUT_MS,
      label: "Library file upload",
    },
  );
}

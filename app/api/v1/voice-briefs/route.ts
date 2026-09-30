import { NextResponse } from "next/server";

import { enforceSameOrigin } from "@/lib/auth/request-security";
import { proxyToBackend } from "@/lib/bff";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

// Speech has a 30 s server budget plus one upload on a slow 4G link.
const VOICE_UPLOAD_TIMEOUT_MS = 45_000;
const AUDIO_MIMES = ["audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav"];
const UUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
const VOICE_BRIEF_ID = /^vb-[0-9A-Za-z]{10,40}$/;

function error(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

/**
 * Streams one voice recording to the api (015 FR-007). The only voice Route
 * Handler: a URL is required for a streamed binary body with abort and retry.
 * Transport only: the api validates, transcribes and drops the audio; nothing
 * is logged or stored here.
 */
export async function POST(request: Request) {
  const blocked = enforceSameOrigin(request);
  if (blocked) return blocked;

  const url = new URL(request.url);
  const locale = url.searchParams.get("locale") ?? "";
  const clientRequestId = url.searchParams.get("clientRequestId") ?? "";
  const sample = url.searchParams.get("sample") === "true";
  const replaces = url.searchParams.get("replaces");
  if (!["id-ID", "en-US"].includes(locale) || !UUID.test(clientRequestId)) {
    return error(422, "VALIDATION_ERROR", "Invalid voice upload parameters");
  }
  if (replaces && !VOICE_BRIEF_ID.test(replaces)) {
    return error(422, "VALIDATION_ERROR", "Invalid voice upload parameters");
  }
  const rawType = request.headers.get("content-type") ?? "";
  const baseType = rawType.split(";")[0].trim().toLowerCase();
  if (!AUDIO_MIMES.includes(baseType)) {
    return error(415, "VOICE_FORMAT_UNSUPPORTED", "Unsupported audio type");
  }
  if (!request.body) {
    return error(422, "VOICE_TOO_SHORT", "Empty recording");
  }

  const query = new URLSearchParams({ locale, clientRequestId });
  if (sample) query.set("sample", "true");
  if (replaces) query.set("replaces", replaces);

  return proxyToBackend(request, `/api/v1/voice-briefs?${query.toString()}`, {
    method: "POST",
    headers: { "Content-Type": rawType.slice(0, 80) },
    requestMode: "stream",
    responseMode: "json",
    timeoutMs: VOICE_UPLOAD_TIMEOUT_MS,
    label: "Voice brief upload",
  });
}

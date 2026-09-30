import { NextResponse } from "next/server";

import { proxyToBackend } from "@/lib/bff";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

/** The api ends every answer within 90 s (ASK_TIMEOUT); 100 s leaves room for the close. */
const STREAM_TIMEOUT_MS = 100_000;
/** 1,000-character question plus 6 turns of at most 4,000 characters, with JSON overhead. */
const MAX_BODY_BYTES = 64 * 1024;

/**
 * "Tanya aturan" stream (FR-078): transport only. The api validates the body,
 * runs the G1 gate and rate limits, and answers as SSE (playbook-ask-event.v1).
 * Not resumable and never persisted.
 */
export async function POST(request: Request) {
  const body = await request.text();
  if (body.length === 0 || body.length > MAX_BODY_BYTES) {
    return NextResponse.json(
      { error: { code: "VALIDATION_ERROR", message: "Invalid question" } },
      { status: 422 },
    );
  }
  return proxyToBackend(request, "/api/v1/playbook/ask", {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
    responseMode: "stream",
    timeoutMs: STREAM_TIMEOUT_MS,
    label: "Playbook ask",
  });
}

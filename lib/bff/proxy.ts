import { NextResponse } from "next/server";

import "server-only";

import { internalFetch } from "@/lib/api-client";
import { requireAuthenticatedUser } from "@/lib/auth/require-auth";
import { DemoReadOnlyError } from "@/lib/demo/demo.config";
import type { ApiErrorEnvelope } from "@/lib/types/api";

const DEFAULT_TIMEOUT_MS = 10_000;
const NULL_BODY_STATUSES = new Set([204, 205, 304]);

export type ProxyResponseMode = "json" | "empty" | "stream";

/**
 * - `buffered` (default): forward `init.body` as given
 * - `stream`: forward the incoming `request.body` unbuffered (`duplex: "half"`)
 */
export type ProxyRequestMode = "buffered" | "stream";

export type ProxyInit = {
  /** Api method. Defaults to the incoming request method. */
  method?: string;
  /** Body to forward. Omit for GET. */
  body?: BodyInit;
  /** Extra non-identity headers (identity headers are always rebuilt). */
  headers?: Record<string, string>;
  /** Per-route timeout (ms). Defaults to 10 s. */
  timeoutMs?: number;
  /**
   * - `json` (default): buffer the body and return it as JSON
   * - `empty`: status only
   * - `stream`: pass the api body through unbuffered (SSE), forwarding `Last-Event-ID`
   */
  responseMode?: ProxyResponseMode;
  /** How the request body is forwarded. Defaults to `buffered`. */
  requestMode?: ProxyRequestMode;
  /** Label used in error logs. Defaults to the path. */
  label?: string;
};

function errorResponse(
  status: number,
  code: string,
  message: string,
  requestId: string,
): NextResponse {
  const body: ApiErrorEnvelope = {
    error: { code, message, details: { requestId } },
  };
  return NextResponse.json(body, { status });
}

/** `Last-Event-ID` from the header, or the `lastEventId` query (manual reconnects). */
function lastEventId(req: Request): string | null {
  const raw =
    req.headers.get("last-event-id") ??
    new URL(req.url).searchParams.get("lastEventId");
  return raw && /^\d{1,12}$/.test(raw) ? raw : null;
}

/**
 * Shared BFF transport: authenticates the caller, lets `internalFetch` build the
 * caller headers from the session, enforces a timeout and normalises failures
 * into the api error envelope. Keep route handlers a thin call over it.
 */
export async function proxyToBackend(
  req: Request,
  backendPath: string,
  init: ProxyInit = {},
): Promise<Response> {
  const auth = await requireAuthenticatedUser(req);
  if ("response" in auth) return auth.response;

  const { requestId, user } = auth;
  const {
    method = req.method,
    body,
    headers: extraHeaders,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    responseMode = "json",
    requestMode = "buffered",
    label = backendPath,
  } = init;

  const streamBody = requestMode === "stream" ? req.body : null;

  const headers: Record<string, string> = { ...extraHeaders };
  if (responseMode === "stream") {
    headers.Accept = "text/event-stream";
    const lastId = lastEventId(req);
    if (lastId) headers["Last-Event-ID"] = lastId;
  }

  try {
    const backendRes = await internalFetch(backendPath, {
      method,
      requestId,
      identity: {
        userId: user.userId,
        tenantId: user.activeTenantId,
        demo: user.demo,
      },
      headers,
      ...(streamBody
        ? { body: streamBody, duplex: "half" as const }
        : body !== undefined
          ? { body }
          : {}),
      signal: AbortSignal.any([req.signal, AbortSignal.timeout(timeoutMs)]),
    });

    if (responseMode === "empty") {
      return new Response(null, { status: backendRes.status });
    }

    if (responseMode === "stream") {
      if (!backendRes.ok || !backendRes.body) {
        const text = await backendRes.text().catch(() => "");
        return new Response(text, {
          status: backendRes.status,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(backendRes.body, {
        status: backendRes.status,
        headers: {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache, no-transform",
          "X-Accel-Buffering": "no",
          Connection: "keep-alive",
          "X-Request-Id": requestId,
        },
      });
    }

    if (NULL_BODY_STATUSES.has(backendRes.status)) {
      return new Response(null, { status: backendRes.status });
    }
    const text = await backendRes.text().catch(() => "");
    return new Response(text, {
      status: backendRes.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch (error) {
    if (error instanceof DemoReadOnlyError) {
      return errorResponse(403, "DEMO_READ_ONLY", error.message, requestId);
    }
    console.error(`[BFF ${label}]`, error);
    return errorResponse(502, "INTERNAL_ERROR", "Api unreachable", requestId);
  }
}

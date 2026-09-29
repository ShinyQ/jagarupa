import { NextResponse } from "next/server";

import "server-only";

import { internalFetch } from "@/lib/api-client";
import { requireAuthenticatedUser } from "@/lib/auth/require-auth";
import { DemoReadOnlyError } from "@/lib/demo/demo.config";
import type { ApiErrorEnvelope } from "@/lib/types/api";

const DEFAULT_TIMEOUT_MS = 10_000;

export type ProxyResponseMode = "json" | "empty" | "stream";

export type ProxyInit = {
  /** Backend method. Defaults to the incoming request method. */
  method?: string;
  /** Body to forward (string, FormData, …). Omit for GET/DELETE. */
  body?: BodyInit;
  /**
   * Extra headers merged after the injected identity headers. Set
   * `Content-Type: application/json` here for JSON bodies; omit it for FormData
   * so fetch can set the multipart boundary.
   */
  headers?: Record<string, string>;
  /** Per-route timeout override (ms). Defaults to 10s. */
  timeoutMs?: number;
  /**
   * How to translate the backend response:
   *  - `json` (default): buffer the body, return it as `application/json`
   *  - `empty`: discard the body, return status only (e.g. DELETE)
   *  - `stream`: pass the backend body through unbuffered (SSE)
   */
  responseMode?: ProxyResponseMode;
  /** Label used in error logs, e.g. `"Threads GET"`. Defaults to the path. */
  label?: string;
  /** Client-facing message when the backend is unreachable / times out. */
  errorMessage?: string;
};

/**
 * Shared BFF transport. Authenticates the caller, forwards identity headers
 * (`X-User-Id` / `X-User-Email`) to FastAPI via `internalFetch`, enforces a
 * timeout, and normalises failures into an `ApiErrorEnvelope`. This is the one
 * place BFF proxy plumbing lives — keep route handlers a thin one-liner over it.
 *
 * See AGENTS.md → "Data access convention" for when to use a BFF route vs a
 * Server Action.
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
    label = backendPath,
    errorMessage = "Backend unreachable",
  } = init;

  const headers: Record<string, string> = {
    "X-User-Id": user.id,
    "X-User-Email": user.email ?? "",
    ...extraHeaders,
  };

  try {
    const backendRes = await internalFetch(backendPath, {
      method,
      requestId,
      headers,
      ...(body !== undefined ? { body } : {}),
      signal: AbortSignal.timeout(timeoutMs),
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
          "Content-Type": "text/event-stream",
          "Cache-Control": "no-cache",
          Connection: "keep-alive",
        },
      });
    }

    const text = await backendRes.text().catch(() => "");
    return new Response(text, {
      status: backendRes.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch (error) {
    // A demo session hitting a blocked write is a deliberate 403, not a backend
    // failure — surface it as such instead of a misleading "Backend unreachable".
    if (error instanceof DemoReadOnlyError) {
      const err: ApiErrorEnvelope = {
        error: { code: "FORBIDDEN", message: error.message, requestId },
      };
      return NextResponse.json(err, { status: 403 });
    }
    console.error(`[BFF ${label}]`, error);
    const err: ApiErrorEnvelope = {
      error: { code: "INTERNAL", message: errorMessage, requestId },
    };
    return NextResponse.json(err, { status: 502 });
  }
}

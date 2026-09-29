import { NextResponse } from "next/server";

import { login } from "@/lib/actions/auth/auth.service";
import { getRequestId } from "@/lib/api-client/request-id";
import { enforceSameOrigin, getClientIp } from "@/lib/auth/request-security";

// Allow up to 10 login attempts per IP per 60-second sliding window.
// This in-memory limiter is single-instance only and should be replaced by Redis in distributed deployments.
const WINDOW_MS = 60_000;
const MAX_ATTEMPTS = 10;
type RateEntry = { count: number; resetAt: number };
const globalWithRateLimit = globalThis as typeof globalThis & {
  // Best-effort in-memory limiter for single instance/runtime. Use Redis for distributed deployments.
  __loginRateLimit?: Map<string, RateEntry>;
};

function getRateStore(): Map<string, RateEntry> {
  if (!globalWithRateLimit.__loginRateLimit) {
    globalWithRateLimit.__loginRateLimit = new Map();
  }
  return globalWithRateLimit.__loginRateLimit;
}

function consumeAttempt(ip: string): {
  allowed: boolean;
  retryAfterSeconds: number;
} {
  const now = Date.now();
  const store = getRateStore();
  const current = store.get(ip);
  if (!current || current.resetAt <= now) {
    const resetAt = now + WINDOW_MS;
    store.set(ip, { count: 1, resetAt });
    return {
      allowed: true,
      retryAfterSeconds: Math.max(1, Math.ceil((resetAt - now) / 1000)),
    };
  }
  if (current.count >= MAX_ATTEMPTS) {
    return {
      allowed: false,
      retryAfterSeconds: Math.max(1, Math.ceil((current.resetAt - now) / 1000)),
    };
  }
  current.count += 1;
  store.set(ip, current);
  return {
    allowed: true,
    retryAfterSeconds: Math.max(1, Math.ceil((current.resetAt - now) / 1000)),
  };
}

export async function POST(request: Request) {
  const requestId = getRequestId(request);
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;

  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().includes("application/json")) {
    return NextResponse.json(
      {
        error: {
          code: "BAD_REQUEST",
          message: "Expected application/json body",
        },
      },
      { status: 415 },
    );
  }

  const clientIp = getClientIp(request);
  if (!clientIp) {
    return NextResponse.json(
      {
        error: {
          code: "BAD_REQUEST",
          message: "Client IP is required",
          requestId,
        },
      },
      { status: 400 },
    );
  }

  const rate = consumeAttempt(clientIp);
  if (!rate.allowed) {
    return NextResponse.json(
      { error: { code: "RATE_LIMITED", message: "Too many login attempts" } },
      {
        status: 429,
        headers: { "Retry-After": String(rate.retryAfterSeconds) },
      },
    );
  }

  let email = "";
  try {
    const body = (await request.json()) as { email?: string };
    email = body.email?.trim() ?? "";
  } catch {
    return NextResponse.json(
      {
        error: { code: "BAD_REQUEST", message: "Malformed JSON request body" },
      },
      { status: 400 },
    );
  }

  try {
    await login({ email });
  } catch (error) {
    console.error("Login failed", { requestId, clientIp });
    if (
      error instanceof Error &&
      error.message === "A valid email address is required"
    ) {
      return NextResponse.json(
        { error: { code: "BAD_REQUEST", message: error.message } },
        { status: 400 },
      );
    }
    return NextResponse.json(
      { error: { code: "INTERNAL", message: "Login failed" } },
      { status: 500 },
    );
  }
  return NextResponse.json({ ok: true });
}

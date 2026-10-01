import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import {
  internalFetch,
  type InternalFetchInit,
  toApiError,
} from "@/lib/api-client/internal-fetch";
import { assertPlatformOps } from "@/lib/auth/ops";

const DEFAULT_TIMEOUT_MS = 10_000;

/** Parse a 2xx body; 201 or 202 answers may carry no body. */
export async function readJsonBody<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  const text = await res.text().catch(() => "");
  if (!text) return undefined as T;
  return JSON.parse(text) as T;
}

/**
 * Operator api call: checks the signed session operator flag first (the api
 * re-checks its own allowlist and audits refusals), then calls
 * `/api/v1/ops/*` through `internalFetch` (which forwards `X-JR-Platform-Ops`).
 */
export async function opsJson<T>(
  path: string,
  init: InternalFetchInit = {},
): Promise<T> {
  await assertPlatformOps();
  const res = await internalFetch(path, {
    ...init,
    signal: init.signal ?? AbortSignal.timeout(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) throw await toApiError(res);
  return readJsonBody<T>(res);
}

export function jsonInit(
  method: "POST" | "PUT",
  body?: unknown,
): InternalFetchInit {
  return body === undefined
    ? { method }
    : {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      };
}

export function assertPattern(value: string, pattern: RegExp): string {
  if (typeof value !== "string" || !pattern.test(value)) {
    throw new ActionError("NOT_FOUND");
  }
  return value;
}

export function clampInt(
  value: unknown,
  min: number,
  max: number,
  fallback: number,
): number {
  const n = typeof value === "number" ? Math.round(value) : Number.NaN;
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

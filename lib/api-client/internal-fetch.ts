import { SpanKind, trace } from "@opentelemetry/api";
import "server-only";

import { readSession } from "@/lib/actions/auth/auth.repository";
import { internalApiUrl } from "@/lib/config/backend";
import { assertDemoCanWrite, DemoReadOnlyError } from "@/lib/demo/demo";
import { DEMO_REFUSAL_PATH } from "@/lib/demo/demo.config";
import { ATTR } from "@/lib/telemetry/attributes";
import {
  injectTraceContext,
  setCanonical,
  withSpan,
} from "@/lib/telemetry/spans";
import {
  ApiError,
  type ApiErrorEnvelope,
  isApiErrorCode,
} from "@/lib/types/api";

import { getCallerToken } from "./caller-token";

/** Identity sent to the api. Built from the signed session, never from client input. */
export type CallerIdentity = {
  userId: string;
  tenantId: string | null;
  demo: boolean;
  /** Platform operator flag from the signed session (013); never set for demo. */
  platformOps?: boolean;
};

export type InternalFetchInit = RequestInit & {
  /** Propagated as `X-Request-Id`. */
  requestId?: string;
  /**
   * Explicit identity (sign-in flows, before a session cookie exists).
   * Omit to derive it from the `jr_session` cookie.
   */
  identity?: CallerIdentity | null;
  /**
   * Skip the demo write policy. Only for the server-initiated sign-in call
   * (`POST /api/v1/identity/resolve`), which runs before the demo session exists.
   */
  signIn?: boolean;
};

/** Operator paths (013); only these may carry `X-JR-Platform-Ops`. */
const OPS_PATH_PREFIX = "/api/v1/ops/";

/** Inbound identity headers that must never reach the api from the caller. */
const STRIPPED_HEADER = /^(x-jr-|x-user-|x-tenant-)|^authorization$/i;

/** Operator routes: `X-JR-Platform-Ops` is sent only here (016, 013 guard). */
const OPS_PREFIX = "/api/v1/ops/";
/** Unauthenticated rater routes reached only through `internalFetchStudy`. */
const STUDY_PREFIX = "/api/v1/study/";

const REFUSAL_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function reportDemoRefusal(
  method: string,
  path: string,
  identity: CallerIdentity,
): void {
  trace
    .getTracer("jagarupa-web")
    .startSpan("jagarupa.demo_refused", {
      attributes: {
        [ATTR.JAGARUPA_TENANT]: identity.tenantId ?? "",
        "http.request.method": method,
        "url.path": path,
      },
    })
    .end();
  if (!REFUSAL_METHODS.has(method)) return;
  // Fire and forget: the refusal never waits on the audit write (FR-063).
  void internalFetch(DEMO_REFUSAL_PATH, {
    method: "POST",
    identity,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ method, path: path.slice(0, 200) }),
    signal: AbortSignal.timeout(5_000),
  }).catch(() => undefined);
}

/**
 * Server-only fetch to the internal api. Builds fresh caller headers
 * (`Authorization`, `X-JR-User-Id`, `X-JR-Tenant-Id`, `X-JR-Demo`,
 * `X-Request-Id`, and `X-JR-Platform-Ops` for flagged operators on
 * `/api/v1/ops/*` only) and enforces the demo write policy for every call,
 * including Server Actions.
 */
export async function internalFetch(
  path: string,
  init: InternalFetchInit = {},
): Promise<Response> {
  if (/^https?:\/\//i.test(path) || path.startsWith("//")) {
    throw new Error("Absolute URLs are not allowed in internalFetch");
  }

  const {
    requestId: incomingId,
    identity: explicitIdentity,
    signIn = false,
    ...rest
  } = init;
  const requestId = incomingId ?? crypto.randomUUID();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const pathname = normalizedPath.split("?")[0];
  const method = (rest.method ?? "GET").toString().toUpperCase();

  let identity: CallerIdentity | null = null;
  let platformOps = false;
  if (explicitIdentity !== undefined) {
    identity = explicitIdentity;
    // BFF routes (proxyToBackend) pass the session identity explicitly; the
    // operator flag still comes only from the same signed session.
    if (identity && pathname.startsWith(OPS_PREFIX)) {
      const session = await readSession().catch(() => null);
      platformOps =
        !!session &&
        !session.demo &&
        session.userId === identity.userId &&
        session.platformOps === true;
    }
  } else {
    const session = await readSession().catch(() => null);
    if (session) {
      identity = {
        userId: session.userId,
        tenantId: session.activeTenantId,
        demo: session.demo,
        platformOps: session.platformOps === true,
      };
      platformOps =
        !session.demo &&
        (session as { platformOps?: unknown }).platformOps === true;
    }
  }

  if (!signIn) {
    try {
      await assertDemoCanWrite(method, pathname, { demo: !!identity?.demo });
    } catch (error) {
      if (error instanceof DemoReadOnlyError && identity) {
        reportDemoRefusal(method, pathname, identity);
      }
      throw error;
    }
  }

  const headers = new Headers();
  new Headers(rest.headers).forEach((value, key) => {
    if (!STRIPPED_HEADER.test(key)) headers.set(key, value);
  });
  headers.set("X-Request-Id", requestId);
  if (identity) {
    headers.set("X-JR-User-Id", identity.userId);
    if (identity.tenantId) headers.set("X-JR-Tenant-Id", identity.tenantId);
    headers.set("X-JR-Demo", identity.demo ? "1" : "0");
    if (
      identity.platformOps === true &&
      !identity.demo &&
      pathname.startsWith(OPS_PATH_PREFIX)
    ) {
      headers.set("X-JR-Platform-Ops", "1");
    }
  }
  if (platformOps && identity && pathname.startsWith(OPS_PREFIX)) {
    headers.set("X-JR-Platform-Ops", "1");
  }
  const token = await getCallerToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  return tracedFetch(normalizedPath, method, headers, rest, identity?.tenantId);
}

/**
 * Client span `jr.web.internal_fetch` around the api call with the session
 * tenant, and W3C trace context on the request (016 FR-040).
 */
function tracedFetch(
  path: string,
  method: string,
  headers: Headers,
  init: RequestInit,
  tenantId: string | null | undefined,
): Promise<Response> {
  return withSpan(
    "jr.web.internal_fetch",
    { [ATTR.JAGARUPA_TENANT]: tenantId ?? undefined },
    async (span) => {
      injectTraceContext(headers);
      const res = await fetch(internalApiUrl(path), {
        ...init,
        method,
        headers,
        cache: "no-store",
      });
      span.setAttribute("http.response.status_code", res.status);
      if (res.status >= 500)
        setCanonical(span, { [ATTR.JAGARUPA_OUTCOME]: "error" });
      return res;
    },
    { kind: SpanKind.CLIENT, extra: { "http.request.method": method } },
  );
}

/**
 * Unauthenticated rater call (016 preference studies): only `/api/v1/study/*`,
 * sending the study token, the web caller token and `X-Request-Id`, never
 * tenant or user headers.
 */
export async function internalFetchStudy(
  path: string,
  init: RequestInit & { requestId?: string } = {},
  studyToken: string,
): Promise<Response> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const pathname = normalizedPath.split("?")[0];
  if (
    /^https?:\/\//i.test(path) ||
    path.startsWith("//") ||
    !pathname.startsWith(STUDY_PREFIX) ||
    pathname.includes("..")
  ) {
    throw new Error("internalFetchStudy only reaches /api/v1/study/*");
  }
  if (!studyToken) throw new Error("internalFetchStudy requires a study token");
  const { requestId: incomingId, ...rest } = init;
  const method = (rest.method ?? "GET").toString().toUpperCase();
  const headers = new Headers();
  new Headers(rest.headers).forEach((value, key) => {
    if (!STRIPPED_HEADER.test(key)) headers.set(key, value);
  });
  headers.set("X-Request-Id", incomingId ?? crypto.randomUUID());
  headers.set("X-JR-Study-Token", studyToken);
  const token = await getCallerToken();
  if (token) headers.set("Authorization", ["Bearer", token].join(" "));
  return tracedFetch(normalizedPath, method, headers, rest, null);
}

/** Parse an api error body into an `ApiError`. */
export async function toApiError(res: Response): Promise<ApiError> {
  let body: Partial<ApiErrorEnvelope> | null = null;
  try {
    body = (await res.json()) as Partial<ApiErrorEnvelope>;
  } catch {
    body = null;
  }
  const code = body?.error?.code;
  const fallback =
    res.status === 401
      ? "UNAUTHENTICATED"
      : res.status === 404
        ? "NOT_FOUND"
        : "INTERNAL_ERROR";
  return new ApiError(
    res.status,
    isApiErrorCode(code) ? code : fallback,
    body?.error?.message ?? `api responded ${res.status}`,
    body?.error?.details,
  );
}

/** JSON call to the api; throws `ApiError` on any non-2xx answer. */
export async function apiJson<T>(
  path: string,
  init: InternalFetchInit = {},
): Promise<T> {
  const res = await internalFetch(path, {
    ...init,
    signal: init.signal ?? AbortSignal.timeout(10_000),
  });
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

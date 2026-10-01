import { NextResponse } from "next/server";

type Env = Record<string, string | undefined>;

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function normalizeOrigin(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value.trim());
    if (url.protocol !== "http:" && url.protocol !== "https:") return null;
    return url.origin;
  } catch {
    return null;
  }
}

function firstValue(value: string | null): string | null {
  const first = value?.split(",")[0]?.trim();
  return first || null;
}

function isTrue(value: string | undefined): boolean {
  return value === "true" || value === "1";
}

/**
 * Origins this deployment answers on: the configured allowlist (APP_ORIGINS,
 * APP_URL, NEXT_PUBLIC_APP_URL) plus the request's effective public origin.
 * Forwarded headers are read only when TRUST_PROXY is true, because behind TLS
 * terminating ingress `request.url` is the internal http host and port.
 */
export function allowedOrigins(request: Request, env: Env = process.env): Set<string> {
  const allowed = new Set<string>();
  const configured = [
    ...(env["APP_ORIGINS"] ?? "").split(","),
    env["APP_URL"],
    env["NEXT_PUBLIC_APP_URL"],
  ];
  for (const entry of configured) {
    const origin = normalizeOrigin(entry);
    if (origin) allowed.add(origin);
  }

  const requestUrl = new URL(request.url);
  allowed.add(requestUrl.origin);

  const trustProxy = isTrue(env["TRUST_PROXY"]);
  const proto = (trustProxy && firstValue(request.headers.get("x-forwarded-proto"))) || requestUrl.protocol.replace(/:$/, "");
  const host = (trustProxy && firstValue(request.headers.get("x-forwarded-host"))) || firstValue(request.headers.get("host"));
  if (host) {
    const effective = normalizeOrigin(`${proto}://${host}`);
    if (effective) allowed.add(effective);
  }
  return allowed;
}

/**
 * CSRF check for state-changing routes. A present Origin must match an
 * allowed origin exactly (scheme, host, port). Without Origin, unsafe methods
 * need `Sec-Fetch-Site: same-origin` or a Referer from an allowed origin.
 */
export function isSameOriginRequest(request: Request, env: Env = process.env): boolean {
  const allowed = allowedOrigins(request, env);
  const origin = request.headers.get("origin");
  if (origin !== null) {
    const normalized = normalizeOrigin(origin);
    return normalized !== null && allowed.has(normalized);
  }
  if (SAFE_METHODS.has(request.method.toUpperCase())) return true;

  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite) return fetchSite === "same-origin";

  const referer = normalizeOrigin(request.headers.get("referer"));
  return referer !== null && allowed.has(referer);
}

export function enforceSameOrigin(request: Request): NextResponse | null {
  if (isSameOriginRequest(request)) return null;
  return NextResponse.json(
    { error: { code: "FORBIDDEN", message: "Cross-site request blocked" } },
    { status: 403 },
  );
}

export function getClientIp(request: Request): string | null {
  const xff = request.headers.get("x-forwarded-for");
  if (xff) {
    const first = xff.split(",")[0]?.trim();
    if (first) return first;
  }
  const realIp = request.headers.get("x-real-ip")?.trim();
  return realIp || null;
}

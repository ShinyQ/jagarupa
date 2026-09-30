import { NextResponse } from "next/server";

/** Public origin of this request (honours the ingress forwarded headers). */
export function getBaseUrl(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-host");
  const proto =
    request.headers.get("x-forwarded-proto") ??
    new URL(request.url).protocol.replace(":", "");
  if (forwarded) return `${proto}://${forwarded}`;
  return new URL(request.url).origin;
}

/** 303 so a POSTed form lands on a GET page. */
export function seeOther(request: Request, path: string): NextResponse {
  return NextResponse.redirect(new URL(path, getBaseUrl(request)), 303);
}

export function loginErrorRedirect(
  request: Request,
  reason: string,
): NextResponse {
  const url = new URL("/login", getBaseUrl(request));
  url.searchParams.set("error", reason);
  return NextResponse.redirect(url, 303);
}

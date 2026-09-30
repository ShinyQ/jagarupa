import { type NextRequest, NextResponse } from "next/server";

const SESSION_COOKIE = "jr_session";

/**
 * Optimistic gate for the seller surface and the operator area (013): no
 * session cookie means sign in. The seller and ops layouts verify the
 * signature, tenant and operator flag on every render.
 */
export function proxy(request: NextRequest) {
  if (!request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/app", "/app/:path*", "/ops", "/ops/:path*"],
};

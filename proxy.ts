import { type NextRequest, NextResponse } from "next/server";

const SESSION_COOKIE = "jr_session";

/**
 * Optimistic gate for the seller surface: no session cookie means sign in.
 * The seller layout verifies the signature and tenant on every render.
 */
export function proxy(request: NextRequest) {
  if (!request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/app", "/app/:path*"],
};

import { NextResponse } from "next/server";

export function enforceSameOrigin(request: Request): NextResponse | null {
  const origin = request.headers.get("origin");
  if (!origin) return null;
  const expectedOrigin = new URL(request.url).origin;
  if (origin !== expectedOrigin) {
    return NextResponse.json(
      { error: { code: "FORBIDDEN", message: "Cross-site request blocked" } },
      { status: 403 },
    );
  }
  return null;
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

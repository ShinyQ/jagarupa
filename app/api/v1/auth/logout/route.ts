import { NextResponse } from "next/server";

import { logout } from "@/lib/actions/auth/auth.service";
import { enforceSameOrigin } from "@/lib/auth/request-security";

export async function POST(request: Request) {
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;
  await logout();
  return NextResponse.json({ ok: true });
}

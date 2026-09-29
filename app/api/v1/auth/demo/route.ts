import { NextResponse } from "next/server";

import { writeDemoSession } from "@/lib/actions/auth/auth.repository";
import { enforceSameOrigin } from "@/lib/auth/request-security";
import { isDemoLoginEnabled } from "@/lib/demo/demo.config";

/** One-click demo sign-in. Grants full read access; writes are blocked in `internalFetch`. */
export async function POST(request: Request) {
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;

  if (!isDemoLoginEnabled()) {
    return NextResponse.json(
      { error: { code: "FORBIDDEN", message: "Demo login is disabled" } },
      { status: 403 },
    );
  }

  await writeDemoSession();
  return NextResponse.json({ ok: true });
}

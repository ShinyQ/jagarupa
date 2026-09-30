import { NextResponse } from "next/server";

import { writeSession } from "@/lib/actions/auth/auth.repository";
import { resolveIdentity } from "@/lib/actions/tenancy/tenancy.service";
import { loginErrorRedirect, seeOther } from "@/lib/auth/redirects";
import { enforceSameOrigin } from "@/lib/auth/request-security";
import {
  DEMO_EMAIL,
  DEMO_NAME,
  DEMO_USER_ID,
  isDemoLoginEnabled,
} from "@/lib/demo/demo.config";

export const runtime = "nodejs";

/** One-click demo sign-in (FR-007): resolves `u-demo` via the api, then writes `jr_session`. */
export async function POST(request: Request) {
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;

  if (!isDemoLoginEnabled()) {
    return NextResponse.json(
      { error: { code: "DEMO_READ_ONLY", message: "Demo login is disabled" } },
      { status: 403 },
    );
  }

  try {
    const resolved = await resolveIdentity(DEMO_USER_ID, {
      provider: "demo",
      issuer: "demo",
      subject: "demo",
      email: DEMO_EMAIL,
      emailVerified: true,
      displayName: DEMO_NAME,
    });
    await writeSession({
      userId: resolved.userId,
      provider: "demo",
      email: DEMO_EMAIL,
      name: DEMO_NAME,
      activeTenantId: resolved.activeTenantId,
    });
    return seeOther(request, resolved.activeTenantId ? "/app" : "/no-access");
  } catch (error) {
    console.error("Demo sign-in failed", error);
    return loginErrorRedirect(request, "demo_failed");
  }
}

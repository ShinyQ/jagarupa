import { redirect } from "next/navigation";

import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { OPS_HOME_HREF } from "@/lib/nav/ops-menu";
import type { SessionUser } from "@/lib/types/session";

export { OPS_HOME_HREF };

/**
 * JagaRupa user ids (`u-...`, the id sent as `X-JR-User-Id`) listed in
 * `PLATFORM_OPS_ALLOWLIST`, lower-cased exactly like the api re-check
 * (`Settings.platform_ops_ids`); the api never sees the Entra object id.
 */
function platformOpsAllowlist(): Set<string> {
  return new Set(
    (process.env.PLATFORM_OPS_ALLOWLIST ?? "")
      .split(",")
      .map((entry) => entry.trim().toLowerCase())
      .filter(Boolean),
  );
}

/** True when the user id is allowlisted. Only the Entra ID callback and password sign-in set the session flag from this. */
export function isPlatformOpsAllowlisted(userId: string): boolean {
  return platformOpsAllowlist().has(userId.trim().toLowerCase());
}

/** Flag on the signed session, re-checked against the current allowlist (removal takes effect at once). */
export function hasPlatformOps(session: SessionUser | null): boolean {
  return (
    !!session &&
    session.platformOps === true &&
    !session.demo &&
    (session.provider === "entra" || session.provider === "password") &&
    isPlatformOpsAllowlisted(session.userId)
  );
}

/** Server components and layouts: redirect to sign-in or the no-access page. */
export async function requirePlatformOps(): Promise<SessionUser> {
  const session = await readSession();
  if (!session) redirect("/login");
  if (!hasPlatformOps(session)) redirect("/no-access");
  return session;
}

/** Server Actions: throw `EVAL_FORBIDDEN` (returned as an `ActionResult` error by `withActionResult`). */
export async function assertPlatformOps(): Promise<SessionUser> {
  const session = await readSession();
  if (!session) throw new ActionError("UNAUTHENTICATED");
  if (!hasPlatformOps(session)) throw new ActionError("EVAL_FORBIDDEN");
  return session;
}

/** Route Handlers: 401 without a session, 403 `EVAL_FORBIDDEN` without the operator flag, else null. */
export async function platformOpsRouteGuard(): Promise<Response | null> {
  const session = await readSession();
  if (!session) {
    return Response.json(
      { error: { code: "UNAUTHENTICATED", message: "Authentication required" } },
      { status: 401 },
    );
  }
  if (!hasPlatformOps(session)) {
    return Response.json(
      { error: { code: "EVAL_FORBIDDEN", message: "Platform operations only" } },
      { status: 403 },
    );
  }
  return null;
}

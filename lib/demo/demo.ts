import "server-only";

import { readSession } from "@/lib/actions/auth/auth.repository";
import type { SessionUser } from "@/lib/types/session";

import { DemoReadOnlyError, isDemoRequestAllowed } from "./demo.config";

export {
  DEMO_EMAIL,
  DEMO_NAME,
  DEMO_READ_ONLY_MESSAGE,
  DEMO_TENANT_ID,
  DEMO_USER_ID,
  DemoReadOnlyError,
  isDemoLoginEnabled,
  isDemoRequestAllowed,
} from "./demo.config";

/** True when the caller is signed in via the demo login. */
export async function isDemoSession(): Promise<boolean> {
  try {
    const session = await readSession();
    return session?.demo === true;
  } catch {
    return false;
  }
}

/**
 * Throw `DemoReadOnlyError` unless this request is allowed for the session.
 * Reads always pass; demo writes pass only when allowlisted (`demo.config`).
 * Pass the already-read session to avoid a second cookie read.
 */
export async function assertDemoCanWrite(
  method: string,
  pathname: string,
  session?: Pick<SessionUser, "demo"> | null,
): Promise<void> {
  if (isDemoRequestAllowed(method, pathname)) return;
  const demo =
    session === undefined ? await isDemoSession() : session?.demo === true;
  if (demo) throw new DemoReadOnlyError();
}

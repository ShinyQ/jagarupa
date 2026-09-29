import "server-only";

import { readSession } from "@/lib/actions/auth/auth.repository";

import { DemoReadOnlyError, isDemoRequestAllowed } from "./demo.config";

export {
  DEMO_EMAIL,
  DEMO_NAME,
  DEMO_READ_ONLY_MESSAGE,
  DEMO_USER_ID,
  DemoReadOnlyError,
  isDemoLoginEnabled,
  isDemoRequestAllowed,
} from "./demo.config";

/** True when the caller is signed in via the Demo Login button. */
export async function isDemoSession(): Promise<boolean> {
  try {
    const session = await readSession();
    return session?.demo === true;
  } catch {
    // Outside a request context there is no session, so nothing to restrict.
    return false;
  }
}

/**
 * Throw unless this request is something a demo session may perform.
 * Reads always pass; writes pass only if allowlisted (see `demo.config`).
 */
export async function assertDemoCanWrite(
  method: string,
  pathname: string,
): Promise<void> {
  if (isDemoRequestAllowed(method, pathname)) return;
  if (await isDemoSession()) throw new DemoReadOnlyError();
}

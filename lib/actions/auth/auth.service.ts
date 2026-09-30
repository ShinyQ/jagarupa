import "server-only";

import { clearSession, readSession } from "./auth.repository";
import type { AuthResult, SessionUser } from "./auth.types";

/** The signed-in person, or null. */
export async function getCurrentUser(): Promise<SessionUser | null> {
  return readSession();
}

/** Clear the session cookie. */
export async function logout(): Promise<AuthResult> {
  await clearSession();
  return { ok: true };
}

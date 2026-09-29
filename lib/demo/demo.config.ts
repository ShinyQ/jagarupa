/**
 * Demo-mode configuration. Dependency-free on purpose: `auth.repository` imports
 * `isDemoLoginEnabled` from here, and `demo.ts` imports the session reader from
 * `auth.repository`. Keeping the flag and the error in their own module avoids a
 * circular import between the two.
 */

export const DEMO_USER_ID = "user:demo";
export const DEMO_EMAIL = "demo@mii.co.id";
export const DEMO_NAME = "Demo User";

export const DEMO_READ_ONLY_MESSAGE = "Demo mode is read-only";

/** Thrown when a demo session attempts a write. */
export class DemoReadOnlyError extends Error {
  readonly status = 403;
  readonly code = "FORBIDDEN";

  constructor(message: string = DEMO_READ_ONLY_MESSAGE) {
    super(message);
    this.name = "DemoReadOnlyError";
  }
}

/**
 * Demo login is on unless explicitly disabled, so PoC deployments get it without
 * extra config. Checked in three places: the login page (hide the button), the
 * demo endpoint (403), and the session decoder (so flipping the flag off
 * invalidates demo cookies that were issued while it was on).
 */
export function isDemoLoginEnabled(): boolean {
  const raw = process.env.DEMO_LOGIN_ENABLED?.trim().toLowerCase();
  return raw !== "false" && raw !== "0";
}

const READ_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/**
 * Backend paths a demo session may still write to. Scoped to the conversation
 * path so the chat demo works end to end: start a thread, send turns, stream a
 * reply. Deliberately excludes thread deletion, thread file uploads, and agent
 * management — those are data changes, not the demo.
 *
 * Note these are FastAPI paths, not the BFF route paths. `/api/v1/threads/{id}`
 * on the BFF maps to `/api/v1/threads/{id}/messages` on the backend, which is
 * why POST-a-turn and DELETE-a-thread are cleanly separable here.
 */
const WRITE_ALLOWLIST: Array<{ method: string; pattern: RegExp }> = [
  { method: "POST", pattern: /^\/api\/v1\/chat$/ },
  { method: "POST", pattern: /^\/api\/v1\/threads$/ },
  { method: "POST", pattern: /^\/api\/v1\/threads\/[^/]+\/messages$/ },
];

/** True when a demo session is permitted to issue this request. */
export function isDemoRequestAllowed(
  method: string,
  pathname: string,
): boolean {
  const normalizedMethod = method.toUpperCase();
  if (READ_METHODS.has(normalizedMethod)) return true;
  return WRITE_ALLOWLIST.some(
    (entry) =>
      entry.method === normalizedMethod && entry.pattern.test(pathname),
  );
}

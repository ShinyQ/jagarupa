/**
 * Demo-mode configuration (research R17). Dependency-free on purpose:
 * `auth.repository` imports `isDemoLoginEnabled` from here, and `demo.ts`
 * imports the session reader from `auth.repository`.
 */

export const DEMO_USER_ID = "u-demo";
export const DEMO_EMAIL = "demo@jagarupa.local";
export const DEMO_NAME = "Juri Demo";
export const DEMO_TENANT_ID = "t-umkm-busari";

export const DEMO_READ_ONLY_MESSAGE = "Demo mode is read-only";

/** Thrown when a demo session attempts a write outside the allowlist. */
export class DemoReadOnlyError extends Error {
  readonly status = 403;
  readonly code = "DEMO_READ_ONLY";

  constructor(message: string = DEMO_READ_ONLY_MESSAGE) {
    super(message);
    this.name = "DemoReadOnlyError";
  }
}

/**
 * Demo login is on unless explicitly disabled. Checked by the login page (hide
 * the button), the demo endpoint (403) and the session decoder (so turning the
 * flag off invalidates demo cookies already issued).
 */
export function isDemoLoginEnabled(): boolean {
  const raw = process.env.DEMO_LOGIN_ENABLED?.trim().toLowerCase();
  return raw !== "false" && raw !== "0";
}

const READ_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export const DEMO_REFUSAL_PATH = "/api/v1/audit/demo-refusal";

/**
 * Api paths a demo session may write to. These are FastAPI paths, not BFF
 * paths. Later features extend this list explicitly (FR-009).
 */
const WRITE_ALLOWLIST: Array<{ method: string; pattern: RegExp }> = [
  { method: "POST", pattern: /^\/api\/v1\/runs$/ },
  { method: "POST", pattern: /^\/api\/v1\/runs\/[^/]+\/cancel$/ },
  { method: "POST", pattern: /^\/api\/v1\/audit\/demo-refusal$/ },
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

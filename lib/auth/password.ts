/**
 * Seeded email + password sign-in flag (001 FR-005a, constitution v2.1.0).
 * Dependency-free on purpose: `auth.repository` imports it to reject
 * password sessions once the flag is turned off.
 */

/**
 * On when `PASSWORD_LOGIN_ENABLED` is `true` or `1`, off when `false` or `0`;
 * unset means on outside production builds only (local dev). Deployed dev
 * sets it explicitly (Bicep `seededLoginEnabled`), pilot leaves it off.
 */
export function isPasswordLoginEnabled(): boolean {
  const raw = process.env.PASSWORD_LOGIN_ENABLED?.trim().toLowerCase();
  if (raw === "true" || raw === "1") return true;
  if (raw === "false" || raw === "0") return false;
  return process.env.NODE_ENV !== "production";
}

export const PASSWORD_MAX_LENGTH = 256;
export const EMAIL_MAX_LENGTH = 320;

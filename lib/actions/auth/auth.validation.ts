// Pragmatic format check for common business emails (not a full RFC 5321 parser).
export const EMAIL_PATTERN =
  /^(?!.*\.\.)[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,63}$/i;

export function normalizeEmail(raw: string | undefined): string {
  return raw?.trim().toLowerCase() ?? "";
}

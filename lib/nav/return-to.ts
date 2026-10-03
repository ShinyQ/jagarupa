import { STUDIO_HREF } from "@/lib/nav/seller-menu";

/** Pages that may send the seller to a flow and get them back afterwards. */
const RETURN_PREFIXES: readonly string[] = [STUDIO_HREF];

/**
 * Sanitizes a `returnTo` query value (017 T032): only same-origin, relative
 * paths under an allowed prefix pass, so the param cannot become an open
 * redirect. Returns null for anything else.
 */
export function safeReturnTo(
  raw: string | string[] | null | undefined,
): string | null {
  const value = Array.isArray(raw) ? raw[0] : raw;
  if (!value || value.length > 512) return null;
  if (
    !value.startsWith("/") ||
    value.startsWith("//") ||
    value.includes("\\")
  ) {
    return null;
  }
  let url: URL;
  try {
    url = new URL(value, "https://jagarupa.invalid");
  } catch {
    return null;
  }
  if (url.origin !== "https://jagarupa.invalid") return null;
  const allowed = RETURN_PREFIXES.some(
    (prefix) =>
      url.pathname === prefix || url.pathname.startsWith(`${prefix}/`),
  );
  return allowed ? `${url.pathname}${url.search}` : null;
}

/** Library upload link that brings the seller back to `returnTo` when done. */
export function libraryUploadHref(returnTo?: string | null): string {
  const safe = safeReturnTo(returnTo);
  return safe
    ? `/app/library/upload?returnTo=${encodeURIComponent(safe)}`
    : "/app/library/upload";
}

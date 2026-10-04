/**
 * Top-level ICU argument names of a message (`{facts}`, `{count, plural, ...}`). next-intl does
 * not throw on a missing argument, it logs and renders a fallback, so callers that format a key
 * with server-supplied params check this first and fall back to a key they can fill.
 */
const ARGUMENT = /\{\s*([A-Za-z_][\w]*)\s*[,}]/g;

export function messageArgs(message: string): string[] {
  return [...new Set(Array.from(message.matchAll(ARGUMENT), (m) => m[1]))];
}

export function hasArgs(message: string, params: Record<string, unknown> | undefined): boolean {
  return messageArgs(message).every((name) => params?.[name] !== undefined && params[name] !== null);
}

import type { HalalCertificate, Registration } from "@/lib/actions/brand/brand.types";

export type CertDraft = HalalCertificate & { key: string };
export type RegDraft = Registration & { key: string };

export type ProductOption = { id: string; name: string };
export type PhotoOption = { id: string; thumb: string | null };

/** Normalize api issue paths (`a[0].b`, `/a/0/b`, `a.0.b`) to `a.0.b`. */
export function normalizeIssuePath(path: string): string {
  return path
    .replace(/\[(\d+)\]/g, ".$1")
    .replace(/\//g, ".")
    .replace(/^\.+/, "");
}

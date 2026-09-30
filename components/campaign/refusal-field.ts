import type { ActionErrorPayload } from "@/lib/actions/action-result";

export function stringDetail(details: Record<string, unknown> | undefined, key: string): string | null {
  const value = details?.[key];
  return typeof value === "string" && value.length > 0 ? value.slice(0, 80) : null;
}

/** Top-level brief field of a detail path such as `promo.promoPriceIdr` or `claims[1]`. */
export function briefFieldOf(path: string | null): string | null {
  if (!path) return null;
  const match = /^([A-Za-z]+)/.exec(path);
  return match ? match[1] : null;
}

/** Full field path of a refusal, for example `claims[0]` or `promo.headline` (G1 sends `details.field`). */
export function refusalPath(error: ActionErrorPayload): string | null {
  const direct = stringDetail(error.details, "field");
  if (direct) return direct;
  const findings = error.details?.findings;
  if (Array.isArray(findings) && findings.length > 0) {
    const first = findings[0] as { field?: unknown };
    if (typeof first.field === "string") return first.field.slice(0, 80);
  }
  return null;
}

/** Top-level brief field named by a refusal, from the path or the error code. */
export function refusalField(error: ActionErrorPayload): string | null {
  const direct = stringDetail(error.details, "field");
  if (direct) return briefFieldOf(direct);
  if (error.code === "CLAIM_BLOCKED" || error.code === "CLAIM_CONFIRMATION_REQUIRED") return "claims";
  if (error.code === "PRODUCT_NOT_READY" || error.code === "PRODUCT_NOT_ALLOWED") return "productSkuClusterId";
  if (error.code === "ENGINE_NOT_ALLOWED" || error.code === "ENGINE_UNAVAILABLE") return "imageEngine";
  const findings = error.details?.findings;
  if (Array.isArray(findings) && findings.length > 0) {
    const first = findings[0] as { field?: unknown };
    if (typeof first.field === "string") return briefFieldOf(first.field);
  }
  return null;
}

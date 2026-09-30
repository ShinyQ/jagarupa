"use client";

import { useTranslations } from "next-intl";

import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { localizeError } from "@/lib/i18n/error-message";

function stringDetail(details: Record<string, unknown> | undefined, key: string): string | null {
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

const PATH_PATTERN = /^([A-Za-z]+)(?:\[(\d{1,2})\]|\.(\d{1,2})|\.([A-Za-z]+))?$/;
const PROMO_LABELS: Record<string, string> = {
  headline: "headline",
  percent: "percent",
  normalPriceIdr: "normalPrice",
  promoPriceIdr: "promoPrice",
  startDate: "startDate",
  endDate: "endDate",
};
/**
 * Localized name of a brief field path: "Klaim 1", "Judul promo", "Pesan
 * utama" (also used by the 008 pre-check panel). Null for unknown paths.
 */
export function useBriefFieldLabel(): (path: string | null) => string | null {
  const t = useTranslations("studio.refusal");
  const ts = useTranslations("studio");
  return (path) => {
    const field = path ? PATH_PATTERN.exec(path) : null;
    if (!field) return null;
    const [, top, bracket, dotted, sub] = field;
    const index = bracket ?? dotted;
    if (index !== undefined && (top === "facts" || top === "claims")) {
      return ts(`${top}.item`, { n: Number(index) + 1 });
    }
    if (top === "promo" && sub && PROMO_LABELS[sub]) return ts(`promo.${PROMO_LABELS[sub]}`);
    return t.has(`fields.${top}`) ? t(`fields.${top}`) : null;
  };
}

const FIX_CODES = new Set([
  "INPUT_BLOCKED",
  "CLAIM_BLOCKED",
  "CLAIM_CONFIRMATION_REQUIRED",
  "PRODUCT_NOT_READY",
  "PRODUCT_NOT_ALLOWED",
  "REGULATED_DISPLAY_INVALID",
  "VALIDATION_ERROR",
  "ENGINE_NOT_ALLOWED",
  "ENGINE_UNAVAILABLE",
]);

/**
 * Admission refusal in Bahasa (English on toggle) naming the field to change
 * and a fix (FR-011, T044); the 402 case shows available and required credits.
 * Never shows raw model or service output.
 */
export function RefusalBanner({
  error,
  onDismiss,
}: {
  error: ActionErrorPayload;
  onDismiss?: () => void;
}) {
  const t = useTranslations("studio.refusal");
  const te = useTranslations("errors");

  const pathLabel = useBriefFieldLabel();

  function fieldLabel(path: string | null): string | null {
    if (path && PATH_PATTERN.test(path)) return pathLabel(path);
    const top = refusalField(error);
    return top && t.has(`fields.${top}`) ? t(`fields.${top}`) : null;
  }

  const label = fieldLabel(refusalPath(error));
  const fixKey = FIX_CODES.has(error.code) ? `fix.${error.code}` : null;
  // INSUFFICIENT_CREDITS gets "available and required" from localizeError.
  const text = localizeError(te, error);

  return (
    <MessageBar
      intent="error"
      layout="multiline"
      title={t("title")}
      onDismiss={onDismiss}
      dismissLabel={t("dismiss")}
    >
      <span className="block">{text}</span>
      {label ? <span className="block font-semibold">{t("field", { field: label })}</span> : null}
      {fixKey && t.has(fixKey) ? (
        <span className="block">{t(fixKey, { field: label ?? t("fields.brief") })}</span>
      ) : null}
    </MessageBar>
  );
}

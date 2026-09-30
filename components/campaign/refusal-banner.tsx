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

/** Field named by a refusal: `details.field`, or the first finding's field for CLAIM_BLOCKED. */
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
  const field = refusalField(error);
  const fieldKey = field ? `fields.${field}` : null;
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
      {fieldKey && t.has(fieldKey) ? (
        <span className="block font-semibold">{t("field", { field: t(fieldKey) })}</span>
      ) : null}
    </MessageBar>
  );
}

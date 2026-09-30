import type { ActionErrorPayload } from "@/lib/actions/action-result";

type ErrorsTranslator = {
  (key: string, values?: Record<string, string | number>): string;
  has: (key: string) => boolean;
};

function numberDetail(
  details: Record<string, unknown> | undefined,
  key: string,
): number | null {
  const value = details?.[key];
  return typeof value === "number" ? value : null;
}

/**
 * Localized text for an action error, from the `errors` namespace
 * (`errors.<CODE>` plus an optional detail line).
 */
export function localizeError(
  t: ErrorsTranslator,
  error: Pick<ActionErrorPayload, "code" | "details">,
): string {
  const base = t.has(error.code) ? t(error.code) : t("INTERNAL_ERROR");
  if (error.code === "INSUFFICIENT_CREDITS") {
    const available = numberDetail(error.details, "available");
    const required = numberDetail(error.details, "required");
    if (available !== null && required !== null) {
      return `${base} ${t("detail.INSUFFICIENT_CREDITS", { available, required })}`;
    }
  }
  if (error.code === "QUEUE_FULL") {
    const max = numberDetail(error.details, "maxQueuedRuns");
    if (max !== null) return `${base} ${t("detail.QUEUE_FULL", { max })}`;
  }
  return base;
}

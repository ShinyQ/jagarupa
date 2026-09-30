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

function stringDetail(
  details: Record<string, unknown> | undefined,
  key: string,
): string | null {
  const value = details?.[key];
  return typeof value === "string" && value.length > 0 ? value.slice(0, 120) : null;
}

const BYTES_PER_MB = 1024 * 1024;

/** Detail line for the 003 library codes (specs/003-smart-asset-library/contracts/error-codes.md). */
function libraryDetail(
  t: ErrorsTranslator,
  error: Pick<ActionErrorPayload, "code" | "details">,
): string | null {
  const { details } = error;
  switch (error.code) {
    case "LIBRARY_BATCH_TOO_LARGE": {
      const max = numberDetail(details, "max");
      return max !== null ? t("detail.LIBRARY_BATCH_TOO_LARGE", { max }) : null;
    }
    case "LIBRARY_FILE_TOO_LARGE": {
      const max = numberDetail(details, "max");
      if (max === null) return null;
      const maxMb = Math.round(max / BYTES_PER_MB);
      const fileName = stringDetail(details, "fileName");
      return fileName
        ? t("detail.LIBRARY_FILE_TOO_LARGE", { fileName, maxMb })
        : t("detail.LIBRARY_FILE_TOO_LARGE_GENERIC", { maxMb });
    }
    case "LIBRARY_UNSUPPORTED_TYPE": {
      const fileName = stringDetail(details, "fileName");
      return fileName ? t("detail.LIBRARY_UNSUPPORTED_TYPE", { fileName }) : null;
    }
    case "LIBRARY_CAP_REACHED": {
      const limit = numberDetail(details, "limit");
      const current = numberDetail(details, "current");
      const cap = stringDetail(details, "cap");
      if (limit === null || current === null) return null;
      return cap === "ingest30d"
        ? t("detail.LIBRARY_CAP_REACHED_ingest30d", { limit, current })
        : t("detail.LIBRARY_CAP_REACHED_active", { limit, current });
    }
    default:
      return null;
  }
}

const ENGINE_NOT_ALLOWED_REASONS = [
  "unknown_engine",
  "not_offered",
  "not_allowed",
  "preview_disabled",
  "parity_hidden",
  "default_not_allowed",
];

/** Detail line for the 005 engine codes (specs/005-image-engine-providers/contracts/error-codes.md). */
function engineDetail(
  t: ErrorsTranslator,
  error: Pick<ActionErrorPayload, "code" | "details">,
): string | null {
  if (error.code === "ENGINE_NOT_ALLOWED") {
    const reason = stringDetail(error.details, "reason");
    return reason && ENGINE_NOT_ALLOWED_REASONS.includes(reason)
      ? t(`detail.ENGINE_NOT_ALLOWED_${reason}`)
      : null;
  }
  if (error.code === "ENGINE_UNAVAILABLE") {
    const availability = stringDetail(error.details, "availability");
    return availability === "not_deployed" || availability === "no_quota"
      ? t(`detail.ENGINE_UNAVAILABLE_${availability}`)
      : null;
  }
  return null;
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
  const library = libraryDetail(t, error);
  if (library) return `${base} ${library}`;
  if (error.code === "BRANDKIT_NOT_ENOUGH_PRODUCTS") {
    const min = numberDetail(error.details, "min");
    const selected = numberDetail(error.details, "selected");
    if (min !== null && selected !== null) {
      return `${base} ${t("detail.BRANDKIT_NOT_ENOUGH_PRODUCTS", { min, selected })}`;
    }
  }
  if (error.code === "BRANDKIT_CAP_REACHED") {
    const limit = numberDetail(error.details, "limit");
    if (limit !== null) return `${base} ${t("detail.BRANDKIT_CAP_REACHED", { limit })}`;
  }
  const engine = engineDetail(t, error);
  if (engine) return `${base} ${engine}`;
  if (error.code === "QUEUE_FULL") {
    const max = numberDetail(error.details, "maxQueuedRuns");
    if (max !== null) return `${base} ${t("detail.QUEUE_FULL", { max })}`;
  }
  return base;
}

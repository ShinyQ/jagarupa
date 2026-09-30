/** Error codes frozen for 001 (specs/001-platform-foundation/contracts/error-codes.md) plus 003 and 004 additions. */
export const API_ERROR_CODES = [
  "UNAUTHENTICATED",
  "NO_ACCESS",
  "TENANT_FORBIDDEN",
  "ROLE_FORBIDDEN",
  "DEMO_READ_ONLY",
  "NOT_FOUND",
  "VALIDATION_ERROR",
  "INPUT_BLOCKED",
  "G1_UNAVAILABLE",
  "INSUFFICIENT_CREDITS",
  "QUEUE_FULL",
  "ENGINE_NOT_ALLOWED",
  "RUN_NOT_CANCELLABLE",
  "RUN_HISTORY_EXPIRED",
  "SYSTEM_RESTART",
  "INTERNAL_ERROR",
  // 003 smart asset library (specs/003-smart-asset-library/contracts/error-codes.md)
  "LIBRARY_BATCH_TOO_LARGE",
  "LIBRARY_FILE_TOO_LARGE",
  "LIBRARY_UNSUPPORTED_TYPE",
  "LIBRARY_CAP_REACHED",
  "LIBRARY_HASH_MISMATCH",
  "LIBRARY_BATCH_STATE",
  "LIBRARY_CONFLICT",
  "LIBRARY_INVALID_OPERATION",
  "LIBRARY_ASSET_UNAVAILABLE",
  "SEARCH_UNAVAILABLE",
  // 004 auto brand kit (specs/004-auto-brand-kit/contracts/error-codes.md)
  "BRANDKIT_INPUT_INELIGIBLE",
  "BRANDKIT_NOT_ENOUGH_PRODUCTS",
  "BRANDKIT_RUN_ACTIVE",
  "BRANDKIT_CAP_REACHED",
  "BRANDKIT_DRAFT_EXISTS",
  "BRANDKIT_CONFLICT",
  "BRANDKIT_BLOCKED_TERMS",
  "BRANDKIT_EDIT_INVALID",
  "BRANDKIT_ALREADY_ACTIVE",
  "BRAND_KIT_NONE",
  "BRANDKIT_SYNTHESIS_FAILED",
  "BRANDKIT_VALIDATION_FAILED",
  "REGULATED_FORMAT_INVALID",
  "REGULATED_ATTESTATION_REQUIRED",
] as const;

export type ApiErrorCode = (typeof API_ERROR_CODES)[number];

export type ApiErrorBody = {
  code: string;
  message: string;
  details?: Record<string, unknown>;
};

export type ApiErrorEnvelope = {
  error: ApiErrorBody;
};

export function isApiErrorCode(value: unknown): value is ApiErrorCode {
  return (
    typeof value === "string" &&
    (API_ERROR_CODES as readonly string[]).includes(value)
  );
}

/** Thrown by `apiJson` when the api answers with an error envelope. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly details?: Record<string, unknown>;

  constructor(
    status: number,
    code: ApiErrorCode,
    message: string,
    details?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

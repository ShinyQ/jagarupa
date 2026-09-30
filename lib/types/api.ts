/** Error codes frozen for 001 (specs/001-platform-foundation/contracts/error-codes.md). */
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

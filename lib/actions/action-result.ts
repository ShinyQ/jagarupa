import { DemoReadOnlyError } from "@/lib/demo/demo.config";
import { ApiError, type ApiErrorCode } from "@/lib/types/api";

/** Error codes surfaced to the UI; rendered as `errors.<code>` from the message files. */
export type ActionErrorCode = ApiErrorCode;

export interface ActionErrorPayload {
  code: ActionErrorCode;
  /** Developer fallback only; the UI renders `errors.<code>`. */
  message: string;
  details?: Record<string, unknown>;
  referenceId?: string;
}

export type ActionResult<T> =
  { ok: true; data: T } | { ok: false; error: ActionErrorPayload };

/** Throw from a service to return a specific code without calling the api. */
export class ActionError extends Error {
  code: ActionErrorCode;
  details?: Record<string, unknown>;

  constructor(
    code: ActionErrorCode,
    message: string = code,
    details?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ActionError";
    this.code = code;
    this.details = details;
  }
}

export function createSuccessResult<T>(data: T): ActionResult<T> {
  return { ok: true, data };
}

export function createErrorResult<T = never>(
  error: ActionErrorPayload,
): ActionResult<T> {
  return { ok: false, error };
}

export function isActionError(error: unknown): error is ActionError {
  return error instanceof ActionError;
}

export function toActionErrorPayload(error: unknown): ActionErrorPayload {
  if (error instanceof ApiError || error instanceof ActionError) {
    return {
      code: error.code,
      message: error.message,
      ...(error.details ? { details: error.details } : {}),
    };
  }
  if (error instanceof DemoReadOnlyError) {
    return { code: "DEMO_READ_ONLY", message: error.message };
  }
  const referenceId = crypto.randomUUID();
  console.error(`[Server Action Error][${referenceId}]`, error);
  return {
    code: "INTERNAL_ERROR",
    message: "Unexpected error",
    details: { requestId: referenceId },
    referenceId,
  };
}

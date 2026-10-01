/** Error codes frozen for 001 (specs/001-platform-foundation/contracts/error-codes.md) plus 003 to 007, 009 to 011, 013, 014 and 016 additions. */
export const API_ERROR_CODES = [
  "UNAUTHENTICATED",
  "INVALID_CREDENTIALS",
  "PASSWORD_LOGIN_DISABLED",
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
  // 005 image engine providers (specs/005-image-engine-providers/contracts/error-codes.md)
  "ENGINE_UNAVAILABLE",
  "IMAGE_PLAN_INVALID",
  "PROBE_SCENE_UNKNOWN",
  "IMAGE_QUALITY_CEILING",
  "IMAGE_QUOTA_EXHAUSTED",
  "IMAGE_SAFETY_UNAVAILABLE",
  "IMAGE_ENGINE_ERROR",
  // 006 campaign engine (specs/006-campaign-engine/contracts/error-codes.md)
  "CLAIM_BLOCKED",
  "CLAIM_CONFIRMATION_REQUIRED",
  "PRODUCT_NOT_READY",
  "PRODUCT_NOT_ALLOWED",
  "REGULATED_DISPLAY_INVALID",
  "ESTIMATE_UNAVAILABLE",
  "PICK_NOT_AWAITED",
  "CANDIDATE_NOT_FOUND",
  "REPLAY_PIN_LIMIT",
  "REPLAY_SOURCE_INVALID",
  "REPLAY_ACTION_UNAVAILABLE",
  "BRIEF_AGENT_FAILED",
  "ART_DIRECTOR_FAILED",
  "NO_CANDIDATES",
  "RUN_DEADLINE_EXCEEDED",
  "MODEL_POLICY_VIOLATION",
  // 011 campaign library (specs/011-campaign-library-mcp/contracts/error-codes.md)
  "CAMPAIGN_LIBRARY_NOT_FOUND",
  "STYLE_REF_NOT_ELIGIBLE",
  "STYLE_REF_LIMIT",
  "TOOL_CALLER_FORBIDDEN",
  "TENANT_CONTEXT_INVALID",
  // 007 guardian and slop detector (specs/007-guardian-and-slop-detector/contracts/error-codes.md)
  "GUARDIAN_REPORT_UNAVAILABLE",
  "GUARDIAN_EVIDENCE_NOT_FOUND",
  "GUARDIAN_CONFIG_INVALID",
  // 008 rules packs and compliance (specs/008-rules-packs-compliance/contracts/error-codes.md)
  "RULES_UNAVAILABLE",
  "RULE_NOT_OVERRIDABLE",
  "CONFIRMATION_REASON_INVALID",
  "FINDING_NOT_OPEN",
  "PACK_NOT_FOUND",
  "ASK_INPUT_BLOCKED",
  "ASK_RATE_LIMITED",
  "ASK_UNAVAILABLE",
  "ASK_TIMEOUT",
  // 014 campaign planner (specs/014-campaign-planner/contracts/error-codes.md)
  "PLAN_NOT_FOUND",
  "PLAN_ITEM_NOT_FOUND",
  "CUSTOM_MOMENT_NOT_FOUND",
  "PLAN_STALE",
  "PLAN_LIMIT_REACHED",
  "PLAN_TOO_MANY_ITEMS",
  "DEMO_PLAN_LIMIT",
  "PLAN_NOT_EDITABLE",
  "PLAN_ITEM_NOT_EDITABLE",
  "PLAN_ITEM_DUPLICATE",
  "MOMENT_DATE_UNSET",
  "MOMENT_OUT_OF_PERIOD",
  "PLAN_ESTIMATE_STALE",
  "PLAN_ESTIMATE_UNAVAILABLE",
  "PLAN_PRECHECK_BLOCKED",
  "PLAN_MAJOR_UNCONFIRMED",
  "PLAN_ITEMS_NOT_READY",
  "PLAN_CREDITS_INSUFFICIENT",
  "PLAN_PRECHECK_UNAVAILABLE",
  "CUSTOM_MOMENT_LIMIT",
  "CUSTOM_MOMENT_INVALID",
  "CUSTOM_MOMENT_BLOCKED",
  "CUSTOM_MOMENT_IN_USE",
  "PLANNER_PERIOD_INVALID",
  // 009 composer and channel export (specs/009-composer-and-channel-export/contracts/error-codes.md)
  "EXPORT_LOCKED",
  "EXPORT_NOTHING_EXPORTABLE",
  // 010 approval and audit (specs/010-approval-and-audit/contracts/error-codes.md)
  "APPROVAL_INVALID_TRANSITION",
  "APPROVAL_CONFLICT",
  "APPROVAL_OPEN_ITEMS",
  "APPROVAL_NO_ELIGIBLE_ASSETS",
  "APPROVAL_STALE",
  "APPROVAL_COMMENT_REQUIRED",
  "APPROVAL_NOT_APPLICABLE",
  "APPROVAL_REVISION_INVALID",
  "APPROVAL_METHOD_REQUIRED",
  // 016 eval and observability (specs/016-eval-and-observability/contracts/error-codes.md)
  "EVAL_FORBIDDEN",
  "EVAL_RUN_ACTIVE",
  "EVAL_RUN_NOT_FOUND",
  "EVAL_RUN_NOT_ACTIVE",
  "EVAL_DATASET_UNKNOWN",
  "EVAL_DATASET_NOT_RUNNABLE",
  "EVAL_BUDGET_EXCEEDED",
  "EVAL_SUMMARY_INVALID",
  "EVAL_LABEL_DUPLICATE",
  "STUDY_SOURCE_INVALID",
  "STUDY_NOT_DRAFT",
  "STUDY_INCOMPLETE",
  "STIMULUS_TOO_LARGE",
  "STUDY_LINK_INVALID",
  "RATING_DUPLICATE",
  "RATE_LIMITED",
  "CALIBRATION_CONSENT_MISSING",
  "CALIBRATION_LABEL_DUPLICATE",
  "CALIBRATION_INCOMPLETE",
  "RUN_NOT_FOUND",
  "TRACE_EXPIRED",
  // 013 brand health dashboard (specs/013-brand-health-dashboard/contracts/error-codes.md)
  "HEALTH_PERIOD_INVALID",
  "HEALTH_FILTER_INVALID",
  "BRAND_NOT_FOUND",
  "RULE_NOT_FOUND",
  "OPS_FORBIDDEN",
  "HEALTH_COMPUTE_TIMEOUT",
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

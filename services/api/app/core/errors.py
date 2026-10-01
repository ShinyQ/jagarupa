"""Error envelope and stable error codes (contracts/error-codes.md)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

ERROR_STATUS: dict[str, int] = {
    "UNAUTHENTICATED": 401,
    "INVALID_CREDENTIALS": 401,
    "PASSWORD_LOGIN_DISABLED": 403,
    "NO_ACCESS": 403,
    "TENANT_FORBIDDEN": 403,
    "ROLE_FORBIDDEN": 403,
    "DEMO_READ_ONLY": 403,
    "NOT_FOUND": 404,
    "VALIDATION_ERROR": 422,
    "INPUT_BLOCKED": 422,
    "G1_UNAVAILABLE": 503,
    "INSUFFICIENT_CREDITS": 402,
    "QUEUE_FULL": 429,
    "ENGINE_NOT_ALLOWED": 422,
    "ENGINE_UNAVAILABLE": 422,
    "IMAGE_PLAN_INVALID": 422,
    "PROBE_SCENE_UNKNOWN": 422,
    "RUN_NOT_CANCELLABLE": 409,
    "RUN_HISTORY_EXPIRED": 410,
    "LIBRARY_BATCH_TOO_LARGE": 422,
    "LIBRARY_FILE_TOO_LARGE": 413,
    "LIBRARY_UNSUPPORTED_TYPE": 415,
    "LIBRARY_CAP_REACHED": 409,
    "LIBRARY_HASH_MISMATCH": 422,
    "LIBRARY_BATCH_STATE": 409,
    "LIBRARY_CONFLICT": 412,
    "LIBRARY_INVALID_OPERATION": 422,
    "LIBRARY_ASSET_UNAVAILABLE": 409,
    "SEARCH_UNAVAILABLE": 503,
    "BRANDKIT_INPUT_INELIGIBLE": 422,
    "BRANDKIT_NOT_ENOUGH_PRODUCTS": 422,
    "BRANDKIT_RUN_ACTIVE": 409,
    "BRANDKIT_CAP_REACHED": 429,
    "BRANDKIT_DRAFT_EXISTS": 409,
    "BRANDKIT_CONFLICT": 412,
    "BRANDKIT_BLOCKED_TERMS": 422,
    "BRANDKIT_EDIT_INVALID": 422,
    "BRANDKIT_ALREADY_ACTIVE": 409,
    "BRAND_KIT_NONE": 404,
    "REGULATED_FORMAT_INVALID": 422,
    "REGULATED_ATTESTATION_REQUIRED": 422,
    # 006 campaign engine
    "CLAIM_BLOCKED": 422,
    "CLAIM_CONFIRMATION_REQUIRED": 422,
    "PRODUCT_NOT_READY": 422,
    "PRODUCT_NOT_ALLOWED": 422,
    "REGULATED_DISPLAY_INVALID": 422,
    "ESTIMATE_UNAVAILABLE": 503,
    "PICK_NOT_AWAITED": 409,
    "CANDIDATE_NOT_FOUND": 404,
    "REPLAY_PIN_LIMIT": 409,
    "REPLAY_SOURCE_INVALID": 409,
    "REPLAY_ACTION_UNAVAILABLE": 409,
    # 011 campaign library and MCP tools
    "CAMPAIGN_LIBRARY_NOT_FOUND": 404,
    "STYLE_REF_NOT_ELIGIBLE": 422,
    "STYLE_REF_LIMIT": 422,
    "TOOL_CALLER_FORBIDDEN": 403,
    "TENANT_CONTEXT_INVALID": 401,
    "CHANNEL_CHECK_UNAVAILABLE": 503,
    # 009 composer and channel export
    "EXPORT_LOCKED": 403,
    "EXPORT_NOTHING_EXPORTABLE": 409,
    "CHANNEL_UNKNOWN": 422,
    "IMAGE_TOO_LARGE": 413,
    "IMAGE_UNREADABLE": 422,
    # 007 Guardian report and evidence links; config refusal at startup.
    "GUARDIAN_REPORT_UNAVAILABLE": 409,
    "GUARDIAN_EVIDENCE_NOT_FOUND": 404,
    "GUARDIAN_CONFIG_INVALID": 500,
    # 008: the rules scan cannot run (fail closed).
    "RULES_UNAVAILABLE": 503,
    # 008 rules packs and playbook
    "RULE_NOT_OVERRIDABLE": 409,
    "CONFIRMATION_REASON_INVALID": 422,
    "FINDING_NOT_OPEN": 409,
    "PACK_NOT_FOUND": 404,
    "ASK_INPUT_BLOCKED": 422,
    "ASK_RATE_LIMITED": 429,
    "ASK_UNAVAILABLE": 503,
    # 014 campaign planner
    "PLAN_NOT_FOUND": 404,
    "PLAN_ITEM_NOT_FOUND": 404,
    "CUSTOM_MOMENT_NOT_FOUND": 404,
    "PLAN_STALE": 412,
    "PLAN_LIMIT_REACHED": 409,
    "PLAN_TOO_MANY_ITEMS": 422,
    "DEMO_PLAN_LIMIT": 409,
    "PLAN_NOT_EDITABLE": 409,
    "PLAN_ITEM_NOT_EDITABLE": 409,
    "PLAN_ITEM_DUPLICATE": 422,
    "MOMENT_DATE_UNSET": 422,
    "MOMENT_OUT_OF_PERIOD": 422,
    "PLAN_ESTIMATE_STALE": 409,
    "PLAN_ESTIMATE_UNAVAILABLE": 503,
    "PLAN_PRECHECK_BLOCKED": 422,
    "PLAN_MAJOR_UNCONFIRMED": 422,
    "PLAN_ITEMS_NOT_READY": 422,
    "PLAN_CREDITS_INSUFFICIENT": 402,
    "PLAN_PRECHECK_UNAVAILABLE": 503,
    "CUSTOM_MOMENT_LIMIT": 409,
    "CUSTOM_MOMENT_INVALID": 422,
    "CUSTOM_MOMENT_BLOCKED": 422,
    "CUSTOM_MOMENT_IN_USE": 409,
    "PLANNER_PERIOD_INVALID": 422,
    # 010 approval and audit
    "APPROVAL_INVALID_TRANSITION": 409,
    "APPROVAL_CONFLICT": 409,
    "APPROVAL_OPEN_ITEMS": 409,
    "APPROVAL_NO_ELIGIBLE_ASSETS": 409,
    "APPROVAL_STALE": 409,
    "APPROVAL_COMMENT_REQUIRED": 422,
    "APPROVAL_NOT_APPLICABLE": 409,
    "APPROVAL_REVISION_INVALID": 422,
    "APPROVAL_METHOD_REQUIRED": 422,
    # 016 evaluation, preference studies, calibration sets and trace view.
    "EVAL_FORBIDDEN": 403,
    "EVAL_RUN_ACTIVE": 409,
    "EVAL_RUN_NOT_FOUND": 404,
    "EVAL_RUN_NOT_ACTIVE": 409,
    "EVAL_DATASET_UNKNOWN": 422,
    "EVAL_DATASET_NOT_RUNNABLE": 422,
    "EVAL_LABEL_DUPLICATE": 409,
    "STUDY_SOURCE_INVALID": 422,
    "STUDY_NOT_DRAFT": 409,
    "STUDY_INCOMPLETE": 422,
    "STIMULUS_TOO_LARGE": 413,
    "STUDY_LINK_INVALID": 404,
    "RATING_DUPLICATE": 409,
    "RATE_LIMITED": 429,
    "CALIBRATION_CONSENT_MISSING": 422,
    "CALIBRATION_LABEL_DUPLICATE": 409,
    "CALIBRATION_INCOMPLETE": 422,
    "RUN_NOT_FOUND": 404,
    "TRACE_EXPIRED": 410,
    # 013 brand health dashboard
    "HEALTH_PERIOD_INVALID": 422,
    "HEALTH_FILTER_INVALID": 422,
    "BRAND_NOT_FOUND": 404,
    "RULE_NOT_FOUND": 404,
    "OPS_FORBIDDEN": 403,
    "HEALTH_COMPUTE_TIMEOUT": 503,
    # Startup refusal (model policy guard); never returned to a seller request.
    "MODEL_POLICY_VIOLATION": 500,
    "INTERNAL_ERROR": 500,
}

# Terminal-event codes that never appear as HTTP errors.
EVENT_ONLY_CODES = {
    "SYSTEM_RESTART",
    "BRANDKIT_SYNTHESIS_FAILED",
    "BRANDKIT_VALIDATION_FAILED",
    # 005 image engines: terminal run codes and the internal quality ceiling refusal.
    "IMAGE_QUALITY_CEILING",
    "IMAGE_QUOTA_EXHAUSTED",
    "IMAGE_SAFETY_UNAVAILABLE",
    "IMAGE_ENGINE_ERROR",
    # 006 campaign engine terminal run codes.
    "BRIEF_AGENT_FAILED",
    "ART_DIRECTOR_FAILED",
    "NO_CANDIDATES",
    "RUN_DEADLINE_EXCEEDED",
    # 009 composer: missing reason and hook failure recorded on the run (never HTTP errors).
    "SOURCE_ASSET_DELETED",
    "COMPOSER_FAILED",
    # 008 "Tanya aturan" stream-level error (ask.error event only).
    "ASK_TIMEOUT",
    # 016: eval run event and eval run state codes (never HTTP errors).
    "EVAL_BUDGET_EXCEEDED",
    "EVAL_SUMMARY_INVALID",
}

CAMPAIGN_CODES = frozenset(
    {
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
    }
)

# 014 campaign planner (specs/014-campaign-planner/contracts/error-codes.md).
PLANNER_CODES = frozenset(
    c for c in ERROR_STATUS if c.startswith(("PLAN", "CUSTOM_MOMENT", "MOMENT_", "DEMO_PLAN"))
)

ALL_CODES = set(ERROR_STATUS) | EVENT_ONLY_CODES

_DEFAULT_MESSAGES = {
    "UNAUTHENTICATED": "Missing or invalid caller token or identity headers.",
    "INVALID_CREDENTIALS": "Email or password is incorrect.",
    "PASSWORD_LOGIN_DISABLED": "Password sign-in is disabled.",
    "NO_ACCESS": "No active membership in any tenant.",
    "TENANT_FORBIDDEN": "Membership missing, removed, or tenant suspended.",
    "ROLE_FORBIDDEN": "Your role does not allow this operation.",
    "DEMO_READ_ONLY": "Demo sessions are read-mostly; this change is not allowed.",
    "NOT_FOUND": "Not found.",
    "VALIDATION_ERROR": "The request is invalid.",
    "INPUT_BLOCKED": "The input was blocked by the input gate.",
    "G1_UNAVAILABLE": "The input gate is unavailable; the run was refused.",
    "INSUFFICIENT_CREDITS": "Not enough credits for this run.",
    "QUEUE_FULL": "Too many queued runs for this tenant.",
    "ENGINE_NOT_ALLOWED": "Image engine not allowed.",
    "ENGINE_UNAVAILABLE": "The image engine is offered but not deployed or has no quota.",
    "IMAGE_PLAN_INVALID": "The render plan is invalid.",
    "PROBE_SCENE_UNKNOWN": "Unknown probe scene or ratio.",
    "RUN_NOT_CANCELLABLE": "The run already ended.",
    "RUN_HISTORY_EXPIRED": "The run history has expired.",
    "LIBRARY_BATCH_TOO_LARGE": "Too many files in one upload batch.",
    "LIBRARY_FILE_TOO_LARGE": "The file is larger than allowed.",
    "LIBRARY_UNSUPPORTED_TYPE": "Unsupported file type.",
    "LIBRARY_CAP_REACHED": "The library limit has been reached.",
    "LIBRARY_HASH_MISMATCH": "The uploaded file does not match its declared hash.",
    "LIBRARY_BATCH_STATE": "The upload batch is no longer open.",
    "LIBRARY_CONFLICT": "The item was changed by someone else; reload and try again.",
    "LIBRARY_INVALID_OPERATION": "This operation is not allowed for the selected items.",
    "LIBRARY_ASSET_UNAVAILABLE": "The asset is not available for this operation.",
    "SEARCH_UNAVAILABLE": "Search is temporarily unavailable.",
    "BRANDKIT_INPUT_INELIGIBLE": "A selected photo cannot be used for the brand kit.",
    "BRANDKIT_NOT_ENOUGH_PRODUCTS": "Not enough eligible product photos for a brand kit.",
    "BRANDKIT_RUN_ACTIVE": "A brand kit run is already in progress.",
    "BRANDKIT_CAP_REACHED": "The brand kit run limit for the last 24 hours has been reached.",
    "BRANDKIT_DRAFT_EXISTS": "An unconfirmed brand kit draft already exists.",
    "BRANDKIT_CONFLICT": "The brand kit was changed elsewhere; reload and try again.",
    "BRANDKIT_BLOCKED_TERMS": "Remove the blocked terms before confirming the brand kit.",
    "BRANDKIT_EDIT_INVALID": "This edit breaks a brand kit rule.",
    "BRANDKIT_ALREADY_ACTIVE": "This version is already active.",
    "BRAND_KIT_NONE": "The shop has no active brand kit yet.",
    "REGULATED_FORMAT_INVALID": "Some registration or certificate details are invalid.",
    "REGULATED_ATTESTATION_REQUIRED": "Confirm that the details are correct before saving.",
    "CLAIM_BLOCKED": "A claim or promo detail is not allowed.",
    "CLAIM_CONFIRMATION_REQUIRED": "Confirm the flagged claims before starting.",
    "PRODUCT_NOT_READY": "The product photo or its cutout is not ready yet.",
    "PRODUCT_NOT_ALLOWED": "Only one product can be used per campaign.",
    "REGULATED_DISPLAY_INVALID": "Halal or registration display does not match the product data.",
    "ESTIMATE_UNAVAILABLE": "The cost estimate is unavailable; the run cannot start.",
    "PICK_NOT_AWAITED": "This run is not waiting for a pick.",
    "CANDIDATE_NOT_FOUND": "Candidate not found.",
    "REPLAY_PIN_LIMIT": "The pinned replay limit has been reached.",
    "REPLAY_SOURCE_INVALID": "This run cannot be pinned as a replay.",
    "REPLAY_ACTION_UNAVAILABLE": "This action is not available on a replay.",
    "CAMPAIGN_LIBRARY_NOT_FOUND": "Campaign or asset not found.",
    "STYLE_REF_NOT_ELIGIBLE": "The style reference is not an approved asset of this brand.",
    "STYLE_REF_LIMIT": "At most 2 style references can be pinned.",
    "TOOL_CALLER_FORBIDDEN": "This caller may not use this route.",
    "TENANT_CONTEXT_INVALID": "The tenant context token is missing or invalid.",
    "CHANNEL_CHECK_UNAVAILABLE": "The channel check service is not available.",
    "EXPORT_LOCKED": "This file cannot be downloaded or shared yet.",
    "EXPORT_NOTHING_EXPORTABLE": "No composed file can be exported yet.",
    "CHANNEL_UNKNOWN": "Unknown channel.",
    "IMAGE_TOO_LARGE": "The image is larger than allowed.",
    "IMAGE_UNREADABLE": "The image cannot be read as JPEG or PNG.",
    "GUARDIAN_REPORT_UNAVAILABLE": "No Guardian result is available for this run yet.",
    "GUARDIAN_EVIDENCE_NOT_FOUND": "This evidence file does not belong to the run.",
    "GUARDIAN_CONFIG_INVALID": "A Guardian configuration file is invalid.",
    "RULES_UNAVAILABLE": "The rules check is unavailable; try again shortly.",
    "RULE_NOT_OVERRIDABLE": "This finding cannot be confirmed.",
    "CONFIRMATION_REASON_INVALID": "The confirmation reason is invalid.",
    "FINDING_NOT_OPEN": "The finding is no longer open.",
    "PACK_NOT_FOUND": "Rules pack not found.",
    "ASK_INPUT_BLOCKED": "The question was refused by the input gate.",
    "ASK_RATE_LIMITED": "Too many questions; try again shortly.",
    "ASK_UNAVAILABLE": "The rules guide is unavailable right now.",
    "ASK_TIMEOUT": "The answer took too long; try again.",
    "PLAN_NOT_FOUND": "Plan not found.",
    "PLAN_ITEM_NOT_FOUND": "Plan item not found.",
    "CUSTOM_MOMENT_NOT_FOUND": "Custom moment not found.",
    "PLAN_STALE": "The plan was changed elsewhere; reload and try again.",
    "PLAN_LIMIT_REACHED": "The active plan limit has been reached.",
    "PLAN_TOO_MANY_ITEMS": "Too many items in one plan.",
    "DEMO_PLAN_LIMIT": "Demo sessions have a smaller plan limit.",
    "PLAN_NOT_EDITABLE": "This plan can no longer be changed.",
    "PLAN_ITEM_NOT_EDITABLE": "This plan item can no longer be changed.",
    "PLAN_ITEM_DUPLICATE": "The same moment and product appear twice in the plan.",
    "MOMENT_DATE_UNSET": "The date of this moment is not set for that year.",
    "MOMENT_OUT_OF_PERIOD": "The moment is outside the plan period.",
    "PLAN_ESTIMATE_STALE": "The estimate changed; review the new estimate before confirming.",
    "PLAN_ESTIMATE_UNAVAILABLE": "An item estimate is unavailable.",
    "PLAN_PRECHECK_BLOCKED": "Some items have blocked claims or input.",
    "PLAN_MAJOR_UNCONFIRMED": "Confirm the flagged claims of every item first.",
    "PLAN_ITEMS_NOT_READY": "Some items are not ready (product, engine or date).",
    "PLAN_CREDITS_INSUFFICIENT": "Not enough credits for the first item of the plan.",
    "PLAN_PRECHECK_UNAVAILABLE": "The pre-check is unavailable; the plan cannot be confirmed.",
    "CUSTOM_MOMENT_LIMIT": "The custom moment limit has been reached.",
    "CUSTOM_MOMENT_INVALID": "The custom moment is invalid.",
    "CUSTOM_MOMENT_BLOCKED": "The custom moment name was blocked by the input gate.",
    "CUSTOM_MOMENT_IN_USE": "The custom moment is used by an unfinished plan item.",
    "PLANNER_PERIOD_INVALID": "The calendar period is invalid.",
    "APPROVAL_INVALID_TRANSITION": "This action is not allowed in the current approval state.",
    "APPROVAL_CONFLICT": "Another decision happened first. Reload and try again.",
    "APPROVAL_OPEN_ITEMS": "Some findings still need confirmation.",
    "APPROVAL_NO_ELIGIBLE_ASSETS": "No asset can be approved yet.",
    "APPROVAL_STALE": "The asset changed. Check it again before downloading or sharing.",
    "APPROVAL_COMMENT_REQUIRED": "Pick at least one reason, and keep notes within the limit.",
    "APPROVAL_NOT_APPLICABLE": "This result has no approval.",
    "APPROVAL_REVISION_INVALID": "The revised approval request is not valid for this brief.",
    "APPROVAL_METHOD_REQUIRED": "Choose download, ZIP or share to approve these assets.",
    "EVAL_FORBIDDEN": "This page is for the platform operations team only.",
    "EVAL_RUN_ACTIVE": "Another eval run is already queued or running.",
    "EVAL_RUN_NOT_FOUND": "Eval run not found.",
    "EVAL_RUN_NOT_ACTIVE": "The eval run already finished.",
    "EVAL_DATASET_UNKNOWN": "Unknown golden set version.",
    "EVAL_DATASET_NOT_RUNNABLE": "The eval tenant is not seeded or its products are not ready.",
    "EVAL_LABEL_DUPLICATE": "You already labeled this result.",
    "STUDY_SOURCE_INVALID": "The source eval run is incomplete or not a full suite run.",
    "STUDY_NOT_DRAFT": "The study is already open.",
    "STUDY_INCOMPLETE": "A study brief lacks a required stimulus.",
    "STIMULUS_TOO_LARGE": "The file is larger than 10 MB.",
    "STUDY_LINK_INVALID": "This link is no longer valid.",
    "RATING_DUPLICATE": "This pair was already rated.",
    "RATE_LIMITED": "Too many requests; try again shortly.",
    "CALIBRATION_CONSENT_MISSING": "The image lacks a consent attestation.",
    "CALIBRATION_LABEL_DUPLICATE": "You already labeled this image.",
    "CALIBRATION_INCOMPLETE": "Some images are unlabeled or disputed.",
    "RUN_NOT_FOUND": "Run not found.",
    "TRACE_EXPIRED": "The trace is older than the telemetry retention (30 days).",
    "HEALTH_PERIOD_INVALID": "The period is invalid (from after to, in the future or too long).",
    "HEALTH_FILTER_INVALID": "A brand, channel or engine filter is invalid.",
    "BRAND_NOT_FOUND": "Brand not found.",
    "RULE_NOT_FOUND": "Rule not found.",
    "OPS_FORBIDDEN": "This view is for platform operators only.",
    "HEALTH_COMPUTE_TIMEOUT": "This section took too long to compute; try again.",
    "MODEL_POLICY_VIOLATION": "The configured model or reasoning effort breaks the model policy.",
    "INTERNAL_ERROR": "Unexpected error.",
}


class JrError(Exception):
    """Raised anywhere in the api; rendered as the frozen error envelope."""

    def __init__(
        self, code: str, message: str | None = None, details: dict[str, Any] | None = None
    ) -> None:
        if code not in ERROR_STATUS:
            raise ValueError(f"Unknown error code {code}")
        self.code = code
        self.status = ERROR_STATUS[code]
        self.message = message or _DEFAULT_MESSAGES[code]
        self.details = details or {}
        super().__init__(f"{code}: {self.message}")


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code, "message": message}
    if details:
        body["details"] = details
    return {"error": body}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "") or ""


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(JrError)
    async def _jr_error(_: Request, exc: JrError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status, content=error_body(exc.code, exc.message, exc.details)
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ()) if part != "body")
            fields[loc or "body"] = str(err.get("msg", "invalid"))
        return JSONResponse(
            status_code=422,
            content=error_body(
                "VALIDATION_ERROR", _DEFAULT_MESSAGES["VALIDATION_ERROR"], {"fields": fields}
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {
            401: "UNAUTHENTICATED",
            403: "ROLE_FORBIDDEN",
            404: "NOT_FOUND",
            405: "NOT_FOUND",
            422: "VALIDATION_ERROR",
        }.get(exc.status_code, "INTERNAL_ERROR")
        return JSONResponse(
            status_code=exc.status_code if exc.status_code != 405 else 404,
            content=error_body(code, _DEFAULT_MESSAGES[code]),
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=error_body(
                "INTERNAL_ERROR",
                _DEFAULT_MESSAGES["INTERNAL_ERROR"],
                {"requestId": _request_id(request)},
            ),
        )

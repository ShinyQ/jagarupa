import { ActionError } from "@/lib/actions/action-result";
import { REVISION_CHIP_IDS, OTHER_REASON_ID, revisionNeedsNote } from "@/lib/approval/revision-chips";
import {
  APPROVAL_ID_PATTERN,
  APPROVAL_LIMITS,
  type ApprovalClearanceRequest,
  type ApprovalDecisionRequest,
  CLEARANCE_RULE_ID_PATTERN,
  DECISION_REQUEST_ACTIONS,
  type DecisionRequestAction,
  EXPORT_METHODS,
  type ExportMethod,
  FINDING_FINGERPRINT_PATTERN,
  REASON_ID_PATTERN,
} from "@/lib/types/approval";
import { COMPOSED_ASSET_ID_PATTERN } from "@/lib/types/listing-pack";

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid approval request", { field });
}

function commentRequired(action: DecisionRequestAction): never {
  throw new ActionError("APPROVAL_COMMENT_REQUIRED", "Reason or note required", {
    action,
    min: 1,
    max: APPROVAL_LIMITS.note.maxLength,
  });
}

export function assertApprovalId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !APPROVAL_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

function optionalText(value: unknown, max: number, field: string): string | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "string") invalid(field);
  const trimmed = value.trim();
  if (trimmed.length > max) invalid(field);
  return trimmed.length > 0 ? trimmed : undefined;
}

function uniqueIds(value: unknown, pattern: RegExp, max: number, field: string): string[] {
  if (value === undefined || value === null) return [];
  if (!Array.isArray(value)) invalid(field);
  const ids = [...new Set(value)];
  if (ids.length > max || ids.some((id) => typeof id !== "string" || !pattern.test(id))) {
    invalid(field);
  }
  return ids as string[];
}

/**
 * Whitelists and bounds a decision before it leaves the web tier
 * (approval-decision.request.v1). The api validates again against the
 * state machine; this keeps unknown chips and oversized text out.
 */
export function sanitizeDecision(input: unknown): ApprovalDecisionRequest {
  if (!input || typeof input !== "object") invalid("decision");
  const raw = input as Record<string, unknown>;
  if (
    typeof raw.action !== "string" ||
    !(DECISION_REQUEST_ACTIONS as readonly string[]).includes(raw.action)
  ) {
    invalid("action");
  }
  const action = raw.action as DecisionRequestAction;
  if (typeof raw.etag !== "string" || raw.etag.length === 0 || raw.etag.length > 80) invalid("etag");
  if (typeof raw.round !== "number" || !Number.isInteger(raw.round) || raw.round < 0) invalid("round");
  const decision: ApprovalDecisionRequest = { action, etag: raw.etag, round: raw.round };

  if (action === "seller_revise") {
    const chips = uniqueIds(
      raw.reasonChips,
      /^[a-z][a-z0-9_]{2,40}$/,
      APPROVAL_LIMITS.reasonChips.maxItems,
      "reasonChips",
    );
    if (chips.some((chip) => !REVISION_CHIP_IDS.includes(chip))) invalid("reasonChips");
    let note: string | undefined;
    try {
      note = optionalText(raw.note, APPROVAL_LIMITS.note.maxLength, "note");
    } catch {
      commentRequired(action);
    }
    if (chips.length === 0 || (revisionNeedsNote(chips) && !note)) commentRequired(action);
    decision.reasonChips = chips;
    if (note) decision.note = note;
  }
  if (action === "approve_by_export") {
    if (typeof raw.method !== "string" || !(EXPORT_METHODS as readonly string[]).includes(raw.method)) {
      throw new ActionError("APPROVAL_METHOD_REQUIRED", "Export method required", {
        allowed: [...EXPORT_METHODS],
      });
    }
    decision.method = raw.method as ExportMethod;
    const targets = uniqueIds(
      raw.composedAssetIds,
      COMPOSED_ASSET_ID_PATTERN,
      APPROVAL_LIMITS.acknowledgements.maxItems,
      "composedAssetIds",
    );
    if (targets.length > 0) decision.composedAssetIds = targets;
    const acks = uniqueIds(
      raw.acknowledgeSafetyReview,
      COMPOSED_ASSET_ID_PATTERN,
      APPROVAL_LIMITS.acknowledgements.maxItems,
      "acknowledgeSafetyReview",
    );
    if (acks.length > 0) decision.acknowledgeSafetyReview = acks;
  }
  if (action === "withdraw") {
    const comment = optionalText(raw.comment, APPROVAL_LIMITS.comment.maxLength, "comment");
    if (comment) decision.comment = comment;
  }
  return decision;
}

/** Owner confirmation of an open MAJOR finding (approval-clearance.request.v1, FR-013). */
export function sanitizeClearance(input: unknown): ApprovalClearanceRequest {
  if (!input || typeof input !== "object") invalid("clearance");
  const raw = input as Record<string, unknown>;
  if (typeof raw.findingFingerprint !== "string" || !FINDING_FINGERPRINT_PATTERN.test(raw.findingFingerprint)) {
    invalid("findingFingerprint");
  }
  if (typeof raw.ruleId !== "string" || !CLEARANCE_RULE_ID_PATTERN.test(raw.ruleId)) invalid("ruleId");
  if (typeof raw.reasonId !== "string" || !REASON_ID_PATTERN.test(raw.reasonId)) invalid("reasonId");
  const clearance: ApprovalClearanceRequest = {
    kind: "confirm",
    findingFingerprint: raw.findingFingerprint,
    ruleId: raw.ruleId,
    reasonId: raw.reasonId,
  };
  const text = typeof raw.reasonText === "string" ? raw.reasonText.trim() : "";
  const { minLength, maxLength } = APPROVAL_LIMITS.reasonText;
  if (text.length > 0 || raw.reasonId === OTHER_REASON_ID) {
    if (text.length < minLength || text.length > maxLength) {
      throw new ActionError("CONFIRMATION_REASON_INVALID", "Reason text length", {
        field: "reasonText",
        min: minLength,
        max: maxLength,
      });
    }
    clearance.reasonText = text;
  }
  return clearance;
}

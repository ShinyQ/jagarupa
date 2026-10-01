"use server";

import { revalidatePath } from "next/cache";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { assertRunId, JSON_HEADERS } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  ApprovalClearanceRequest,
  ApprovalDecisionRequest,
  ApprovalRequest,
  ExportMethod,
  RevisionPrefill,
} from "@/lib/types/approval";

import { assertApprovalId, sanitizeClearance, sanitizeDecision } from "./approval.service";

/** Approval view of a run's result, or `not_applicable` for replays and unfinished runs (FR-012). */
export async function getRunApproval(runId: string): Promise<ActionResult<ApprovalRequest>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<ApprovalRequest>(`/api/v1/runs/${runId}/approval`);
  });
}

/** Approval view by request id. */
export async function getApproval(approvalId: string): Promise<ActionResult<ApprovalRequest>> {
  return withActionResult(async () => {
    assertApprovalId(approvalId);
    return apiJson<ApprovalRequest>(`/api/v1/approvals/${approvalId}`);
  });
}

/**
 * Owner decision: `seller_revise` (chips and note, FR-014) or `withdraw`.
 * `approve_by_export` goes through `approveByExport`. Returns the updated
 * view; APPROVAL_STALE and APPROVAL_CONFLICT mean the caller should reload.
 */
export async function decideApproval(
  approvalId: string,
  decision: ApprovalDecisionRequest,
): Promise<ActionResult<ApprovalRequest>> {
  return withActionResult(async () => {
    assertApprovalId(approvalId);
    const body = sanitizeDecision(decision);
    const updated = await apiJson<ApprovalRequest>(`/api/v1/approvals/${approvalId}/decisions`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    revalidatePath("/app", "layout");
    return updated;
  });
}

/** Owner confirmation of an open MAJOR finding through the 008 service (FR-013). */
export async function confirmFinding(
  approvalId: string,
  clearance: ApprovalClearanceRequest,
): Promise<ActionResult<ApprovalRequest>> {
  return withActionResult(async () => {
    assertApprovalId(approvalId);
    const body = sanitizeClearance(clearance);
    return apiJson<ApprovalRequest>(`/api/v1/approvals/${approvalId}/clearances`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
  });
}

/** Original brief (with `revisionOf`) plus the revision feedback for the Studio (FR-014). */
export async function getRevisionPrefill(approvalId: string): Promise<ActionResult<RevisionPrefill>> {
  return withActionResult(async () => {
    assertApprovalId(approvalId);
    return apiJson<RevisionPrefill>(`/api/v1/approvals/${approvalId}/revision-prefill`);
  });
}

export type ExportApproval = { approval: ApprovalRequest; recorded: boolean };

/**
 * Approval on export (010 FR-057, 009 FR-049; user, 2026-09-30): the seller's
 * explicit download, ZIP or share action is her approval. Called by the
 * export flow before it asks for read links: records `approve_by_export`
 * with the method when the request is not yet approved, and records nothing
 * when it already is. APPROVAL_OPEN_ITEMS means the action sheet must resolve
 * the open items and retry with the acknowledgements.
 */
export async function approveByExport(
  runId: string,
  input: { method: ExportMethod; composedAssetIds?: string[]; acknowledgeSafetyReview?: string[] },
): Promise<ActionResult<ExportApproval>> {
  return withActionResult(async () => {
    assertRunId(runId);
    const view = await apiJson<ApprovalRequest>(`/api/v1/runs/${runId}/approval`);
    if (view.state === "approved") return { approval: view, recorded: false };
    if (!view.approvalId || !view.allowedActions.includes("approve_by_export")) {
      throw new ActionError("EXPORT_LOCKED", "Export not available", {
        reason: view.state === "withdrawn" ? "approval_withdrawn" : "awaiting_approval",
      });
    }
    const body = sanitizeDecision({
      action: "approve_by_export",
      etag: view.etag,
      round: view.round,
      method: input?.method,
      composedAssetIds: input?.composedAssetIds,
      acknowledgeSafetyReview: input?.acknowledgeSafetyReview,
    });
    const updated = await apiJson<ApprovalRequest>(
      `/api/v1/approvals/${view.approvalId}/decisions`,
      { method: "POST", headers: JSON_HEADERS, body: JSON.stringify(body) },
    );
    revalidatePath("/app", "layout");
    return { approval: updated, recorded: true };
  });
}

"use server";

import { revalidatePath } from "next/cache";

import type { ActionResult } from "@/lib/actions/action-result";
import { assertRunId, JSON_HEADERS } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  ApprovalClearanceRequest,
  ApprovalDecisionRequest,
  ApprovalRequest,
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
 * Owner decision: `seller_approve` (with safety acknowledgements),
 * `seller_revise` (chips and note, FR-014) or `withdraw`. Returns the updated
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

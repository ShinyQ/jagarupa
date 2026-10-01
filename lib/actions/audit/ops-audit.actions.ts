"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { opsJson } from "@/lib/actions/ops-eval/ops-api";
import { type AssetAuditRecord, AUDIT_RECORD_ID_PATTERN, type AuditRecordPage } from "@/lib/types/audit";

/** Same pattern the api enforces on the operator tenant path (010 FR-050). */
const OPS_TENANT_ID_PATTERN = /^t-[a-z0-9-]{3,60}$/;

function tenantPath(tenantId: string): string {
  if (typeof tenantId !== "string" || !OPS_TENANT_ID_PATTERN.test(tenantId)) {
    throw new ActionError("NOT_FOUND");
  }
  return `/api/v1/ops/audit/${tenantId}`;
}

/** Operator, read-only: asset audit records of one tenant (010 FR-050, audited by the api). */
export async function listOpsAuditRecords(
  tenantId: string,
  page = 1,
): Promise<ActionResult<AuditRecordPage>> {
  return withActionResult(async () => {
    const p = Number.isInteger(page) && page >= 1 && page <= 10_000 ? page : 1;
    return opsJson<AuditRecordPage>(`${tenantPath(tenantId)}/records?page=${p}`);
  });
}

/** Operator, read-only: one sealed asset audit record of the tenant. */
export async function getOpsAuditRecord(
  tenantId: string,
  recordId: string,
): Promise<ActionResult<AssetAuditRecord>> {
  return withActionResult(async () => {
    if (typeof recordId !== "string" || !AUDIT_RECORD_ID_PATTERN.test(recordId)) {
      throw new ActionError("NOT_FOUND");
    }
    return opsJson<AssetAuditRecord>(`${tenantPath(tenantId)}/records/${recordId}`);
  });
}

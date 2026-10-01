"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import { type AssetAuditRecord, AUDIT_RECORD_ID_PATTERN } from "@/lib/types/audit";

import { opsAuditBase } from "./ops-audit.service";

/** Platform operators only: one sealed asset audit record of the tenant (010 T085). */
export async function getOperatorAuditRecord(
  tenantId: string,
  recordId: string,
): Promise<ActionResult<AssetAuditRecord>> {
  return withActionResult(async () => {
    const base = opsAuditBase(tenantId);
    if (typeof recordId !== "string" || !AUDIT_RECORD_ID_PATTERN.test(recordId)) {
      throw new ActionError("NOT_FOUND");
    }
    return apiJson<AssetAuditRecord>(`${base}/records/${recordId}`);
  });
}

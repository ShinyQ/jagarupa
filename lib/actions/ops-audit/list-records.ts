"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { AuditRecordFilters, AuditRecordPage } from "@/lib/types/audit";

import { opsAuditBase, opsFilterQuery } from "./ops-audit.service";

/** Platform operators only: asset audit records of one tenant, read-only (010 T085). */
export async function listOperatorAuditRecords(
  tenantId: string,
  filters?: AuditRecordFilters,
): Promise<ActionResult<AuditRecordPage>> {
  return withActionResult(async () =>
    apiJson<AuditRecordPage>(`${opsAuditBase(tenantId)}/records${opsFilterQuery(filters)}`),
  );
}

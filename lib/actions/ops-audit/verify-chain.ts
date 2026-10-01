"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { AuditChainVerify, ChainMode } from "@/lib/types/audit";

import { opsAuditBase } from "./ops-audit.service";

/** Platform operators only: verifies one tenant's audit chain (010 T085). */
export async function verifyOperatorAuditChain(
  tenantId: string,
  mode: ChainMode = "full",
): Promise<ActionResult<AuditChainVerify>> {
  return withActionResult(async () => {
    const base = opsAuditBase(tenantId);
    const m: ChainMode = mode === "incremental" ? "incremental" : "full";
    return apiJson<AuditChainVerify>(`${base}/chain/verify?mode=${m}`, {
      signal: AbortSignal.timeout(30_000),
    });
  });
}

"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { assertApprovalId } from "@/lib/actions/approval/approval.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { AuditExport, AuditExportFormat } from "@/lib/types/audit";

import { opsAuditBase } from "./ops-audit.service";

/**
 * Platform operators only: audit export of one tenant request (010 T085).
 * `pdf` returns the same JSON; the browser renders the PDF.
 */
export async function exportOperatorAudit(
  tenantId: string,
  approvalId: string,
  format: AuditExportFormat,
  locale: "id" | "en",
): Promise<ActionResult<AuditExport>> {
  return withActionResult(async () => {
    const base = opsAuditBase(tenantId);
    assertApprovalId(approvalId);
    const fmt: AuditExportFormat = format === "pdf" ? "pdf" : "json";
    const lang = locale === "en" ? "en" : "id";
    return apiJson<AuditExport>(
      `${base}/approvals/${approvalId}/audit-export?format=${fmt}&locale=${lang}`,
      { signal: AbortSignal.timeout(15_000) },
    );
  });
}

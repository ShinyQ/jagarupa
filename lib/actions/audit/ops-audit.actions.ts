"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { assertApprovalId } from "@/lib/actions/approval/approval.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { opsJson } from "@/lib/actions/ops-eval/ops-api";
import {
  type AssetAuditRecord,
  type AuditChainVerify,
  type AuditExport,
  type AuditExportFormat,
  type AuditRecordFilters,
  AUDIT_RECORD_ID_PATTERN,
  type AuditRecordPage,
  type ChainMode,
} from "@/lib/types/audit";

/** Same pattern the api enforces on the operator tenant path (010 FR-050). */
const OPS_TENANT_ID_PATTERN = /^t-[a-z0-9-]{3,60}$/;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const CHANNEL_ID_PATTERN = /^[a-z][a-z0-9_]{1,59}$/;
const RULE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/;

function tenantPath(tenantId: string): string {
  if (typeof tenantId !== "string" || !OPS_TENANT_ID_PATTERN.test(tenantId)) {
    throw new ActionError("NOT_FOUND");
  }
  return `/api/v1/ops/audit/${tenantId}`;
}

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid audit filter", { field });
}

/** Query of the operator record list; the operator api has no brand filter. */
function filterQuery(filters: AuditRecordFilters | undefined): string {
  const params = new URLSearchParams();
  const add = (key: "from" | "to" | "channelId" | "ruleId", pattern: RegExp) => {
    const value = filters?.[key];
    if (value === undefined || value === null || value === "") return;
    if (typeof value !== "string" || !pattern.test(value)) invalid(key);
    params.set(key, value);
  };
  add("from", DATE_PATTERN);
  add("to", DATE_PATTERN);
  add("channelId", CHANNEL_ID_PATTERN);
  add("ruleId", RULE_ID_PATTERN);
  const page = filters?.page;
  if (page !== undefined) {
    if (typeof page !== "number" || !Number.isInteger(page) || page < 1 || page > 10_000) invalid("page");
    params.set("page", String(page));
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** Operator, read-only: asset audit records of one tenant (010 FR-050, T085; audited by the api). */
export async function listOpsAuditRecords(
  tenantId: string,
  filters?: AuditRecordFilters,
): Promise<ActionResult<AuditRecordPage>> {
  return withActionResult(async () =>
    opsJson<AuditRecordPage>(`${tenantPath(tenantId)}/records${filterQuery(filters)}`),
  );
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

/** Operator: verifies one tenant's audit chain (010 T085). */
export async function verifyOpsAuditChain(
  tenantId: string,
  mode: ChainMode = "full",
): Promise<ActionResult<AuditChainVerify>> {
  return withActionResult(async () => {
    const m: ChainMode = mode === "incremental" ? "incremental" : "full";
    return opsJson<AuditChainVerify>(`${tenantPath(tenantId)}/chain/verify?mode=${m}`, {
      signal: AbortSignal.timeout(30_000),
    });
  });
}

/**
 * Operator: audit export of one tenant request (010 T085). `pdf` returns the
 * same JSON; the browser renders the PDF.
 */
export async function exportOpsAudit(
  tenantId: string,
  approvalId: string,
  format: AuditExportFormat,
  locale: "id" | "en",
): Promise<ActionResult<AuditExport>> {
  return withActionResult(async () => {
    const base = tenantPath(tenantId);
    assertApprovalId(approvalId);
    const fmt: AuditExportFormat = format === "pdf" ? "pdf" : "json";
    const lang = locale === "en" ? "en" : "id";
    return opsJson<AuditExport>(
      `${base}/approvals/${approvalId}/audit-export?format=${fmt}&locale=${lang}`,
      { signal: AbortSignal.timeout(15_000) },
    );
  });
}

"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { assertApprovalId } from "@/lib/actions/approval/approval.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import {
  type AssetAuditRecord,
  AUDIT_RECORD_ID_PATTERN,
  type AuditChainVerify,
  type AuditExport,
  type AuditExportFormat,
  type AuditRecordFilters,
  type AuditRecordPage,
  type ChainMode,
} from "@/lib/types/audit";

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const BRAND_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$/;
const CHANNEL_ID_PATTERN = /^[a-z][a-z0-9_]{1,59}$/;
const RULE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/;

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid audit filter", { field });
}

function filterQuery(filters: AuditRecordFilters | undefined): string {
  const params = new URLSearchParams();
  const add = (key: keyof AuditRecordFilters, pattern: RegExp) => {
    const value = filters?.[key];
    if (value === undefined || value === null || value === "") return;
    if (typeof value !== "string" || !pattern.test(value)) invalid(key);
    params.set(key, value);
  };
  add("from", DATE_PATTERN);
  add("to", DATE_PATTERN);
  add("brandId", BRAND_ID_PATTERN);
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

/** Asset audit records of the active tenant with filters and paging (20 per page, FR-042). */
export async function listAuditRecords(
  filters?: AuditRecordFilters,
): Promise<ActionResult<AuditRecordPage>> {
  return withActionResult(async () =>
    apiJson<AuditRecordPage>(`/api/v1/audit/records${filterQuery(filters)}`),
  );
}

/** One sealed asset audit record with every FR-040 field. */
export async function getAuditRecord(recordId: string): Promise<ActionResult<AssetAuditRecord>> {
  return withActionResult(async () => {
    if (typeof recordId !== "string" || !AUDIT_RECORD_ID_PATTERN.test(recordId)) {
      throw new ActionError("NOT_FOUND");
    }
    return apiJson<AssetAuditRecord>(`/api/v1/audit/records/${recordId}`);
  });
}

/**
 * Authoritative JSON export of an approved request (FR-044). `pdf` returns the
 * same JSON (the browser renders the PDF) and records the PDF export in the
 * audit chain (FR-045).
 */
export async function exportAudit(
  approvalId: string,
  format: AuditExportFormat,
  locale: "id" | "en",
): Promise<ActionResult<AuditExport>> {
  return withActionResult(async () => {
    assertApprovalId(approvalId);
    const fmt: AuditExportFormat = format === "pdf" ? "pdf" : "json";
    const lang = locale === "en" ? "en" : "id";
    return apiJson<AuditExport>(
      `/api/v1/approvals/${approvalId}/audit-export?format=${fmt}&locale=${lang}`,
      { signal: AbortSignal.timeout(15_000) },
    );
  });
}

/** Verifies the tenant audit chain (FR-047, US6). */
export async function verifyAuditChain(
  mode: ChainMode = "full",
): Promise<ActionResult<AuditChainVerify>> {
  return withActionResult(async () => {
    const m: ChainMode = mode === "incremental" ? "incremental" : "full";
    return apiJson<AuditChainVerify>(`/api/v1/audit/chain/verify?mode=${m}`, {
      signal: AbortSignal.timeout(30_000),
    });
  });
}

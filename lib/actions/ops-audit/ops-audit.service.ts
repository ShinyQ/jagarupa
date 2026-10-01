import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import type { AuditRecordFilters } from "@/lib/types/audit";

/** Tenant id pattern of `services/api/app/api/v1/ops_audit.py`. */
export const OPS_AUDIT_TENANT_ID_PATTERN = /^t-[a-z0-9-]{3,60}$/;

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const CHANNEL_ID_PATTERN = /^[a-z][a-z0-9_]{1,59}$/;
const RULE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/;

export function assertTenantId(tenantId: unknown): asserts tenantId is string {
  if (typeof tenantId !== "string" || !OPS_AUDIT_TENANT_ID_PATTERN.test(tenantId)) {
    throw new ActionError("NOT_FOUND");
  }
}

export function opsAuditBase(tenantId: string): string {
  assertTenantId(tenantId);
  return `/api/v1/ops/audit/${tenantId}`;
}

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid audit filter", { field });
}

/** Query of the operator record list; the operator api has no brand filter. */
export function opsFilterQuery(filters: AuditRecordFilters | undefined): string {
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

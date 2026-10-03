import type { AuditRecordFilters } from "@/lib/types/audit";

/** True when any list filter narrows the audit records (server and client safe). */
export function hasAuditFilters(filters: AuditRecordFilters): boolean {
  return Boolean(
    filters.from ||
    filters.to ||
    filters.brandId ||
    filters.channelId ||
    filters.ruleId,
  );
}

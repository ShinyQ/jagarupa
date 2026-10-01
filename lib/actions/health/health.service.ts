import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { apiJson } from "@/lib/api-client";
import { isValidRange } from "@/lib/health/query-params";
import {
  EXPORT_FORMATS,
  type ExportFormat,
  HEALTH_BRAND_ID_PATTERN,
  HEALTH_CHANNEL_ID_PATTERN,
  HEALTH_ENGINE_ID_PATTERN,
  HEALTH_MAX_DAYS,
  HEALTH_PAGE_SIZES,
  HEALTH_PLAN_PATTERN,
  HEALTH_RULE_ID_PATTERN,
  HEALTH_SAFETY_SEVERITY_PATTERN,
  type HealthFilters,
  type HealthPageSize,
  type OpsFilters,
  SAFETY_SOURCES,
  type SafetyEventFilters,
  type SafetySource,
} from "@/lib/types/health";

/**
 * Validation and transport for the health Server Actions. Ids are checked
 * with the contract patterns before any api call (FR-003); the tenant is
 * never part of the query, it comes from the signed session in `internalFetch`.
 */

/** Above the api's 20 s per-section budget so its own timeout code wins. */
const HEALTH_TIMEOUT_MS = 25_000;

function optional(
  value: unknown,
  pattern: RegExp,
  field: string,
): string | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value !== "string" || !pattern.test(value)) {
    throw new ActionError("HEALTH_FILTER_INVALID", field, { field });
  }
  return value;
}

function period(from: unknown, to: unknown) {
  const hasFrom = from !== null && from !== undefined && from !== "";
  const hasTo = to !== null && to !== undefined && to !== "";
  if (!hasFrom && !hasTo) return { from: null, to: null };
  if (
    typeof from !== "string" ||
    typeof to !== "string" ||
    !isValidRange(from, to)
  ) {
    throw new ActionError("HEALTH_PERIOD_INVALID", "period", {
      maxDays: HEALTH_MAX_DAYS,
    });
  }
  return { from, to };
}

export function validateHealthFilters(input: unknown): HealthFilters {
  const raw = (input ?? {}) as Record<string, unknown>;
  return {
    ...period(raw.from, raw.to),
    brandId: optional(raw.brandId, HEALTH_BRAND_ID_PATTERN, "brandId"),
    channelId: optional(raw.channelId, HEALTH_CHANNEL_ID_PATTERN, "channelId"),
    engineId: optional(raw.engineId, HEALTH_ENGINE_ID_PATTERN, "engineId"),
  };
}

export function validateOpsFilters(input: unknown): OpsFilters {
  const raw = (input ?? {}) as Record<string, unknown>;
  return {
    ...period(raw.from, raw.to),
    plan: optional(raw.plan, HEALTH_PLAN_PATTERN, "plan"),
    engineId: optional(raw.engineId, HEALTH_ENGINE_ID_PATTERN, "engineId"),
  };
}

export function validateSafetyEventFilters(
  input: unknown,
): SafetyEventFilters {
  const raw = (input ?? {}) as Record<string, unknown>;
  const source = raw.source ?? null;
  if (
    source !== null &&
    source !== "" &&
    !(SAFETY_SOURCES as readonly unknown[]).includes(source)
  ) {
    throw new ActionError("VALIDATION_ERROR", "source", { field: "source" });
  }
  return {
    source: source ? (source as SafetySource) : null,
    severity: optional(
      raw.severity,
      HEALTH_SAFETY_SEVERITY_PATTERN,
      "severity",
    ),
  };
}

export function validatePage(page: unknown, pageSize: unknown) {
  const p = typeof page === "number" && Number.isInteger(page) ? page : 1;
  const size = (HEALTH_PAGE_SIZES as readonly unknown[]).includes(pageSize)
    ? (pageSize as HealthPageSize)
    : 20;
  return { page: Math.min(Math.max(1, p), 10_000), pageSize: size };
}

export function assertHealthRuleId(ruleId: unknown): asserts ruleId is string {
  if (typeof ruleId !== "string" || !HEALTH_RULE_ID_PATTERN.test(ruleId)) {
    throw new ActionError("RULE_NOT_FOUND");
  }
}

export function assertExportFormat(
  format: unknown,
): asserts format is ExportFormat {
  if (!(EXPORT_FORMATS as readonly unknown[]).includes(format)) {
    throw new ActionError("VALIDATION_ERROR", "format", { field: "format" });
  }
}

function isTimeout(error: unknown): boolean {
  return (
    error instanceof Error &&
    (error.name === "TimeoutError" || error.name === "AbortError")
  );
}

/** GET a health path with the section budget; a local timeout maps to `HEALTH_COMPUTE_TIMEOUT`. */
export async function healthGet<T>(
  path: string,
  query: string,
  section: string,
): Promise<T> {
  try {
    return await apiJson<T>(query ? `${path}?${query}` : path, {
      signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS),
    });
  } catch (error) {
    if (isTimeout(error)) {
      throw new ActionError("HEALTH_COMPUTE_TIMEOUT", "timeout", { section });
    }
    throw error;
  }
}

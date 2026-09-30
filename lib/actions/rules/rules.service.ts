import { ActionError } from "@/lib/actions/action-result";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import {
  type ConfirmFindingRequest,
  FINGERPRINT_PATTERN,
  OTHER_REASON_ID,
  PACK_NAME_PATTERN,
  PACK_NAMESPACE_PATTERN,
  REASON_ID_PATTERN,
  REASON_TEXT_LIMITS,
  RULE_ID_PATTERN,
} from "@/lib/types/rules";

const BRAND_ID_PATTERN = /^b-[0-9A-Za-z]{10,40}$/;

export const JSON_HEADERS = { "Content-Type": "application/json" } as const;

export function assertRunId(runId: unknown): asserts runId is string {
  if (typeof runId !== "string" || !RUN_ID_PATTERN.test(runId)) {
    throw new ActionError("NOT_FOUND");
  }
}

/** Pack path segments; anything else looks like a missing pack (FR-064). */
export function packPath(namespace: unknown, name: unknown): string {
  if (
    typeof namespace !== "string" ||
    typeof name !== "string" ||
    !PACK_NAMESPACE_PATTERN.test(namespace) ||
    !PACK_NAME_PATTERN.test(name)
  ) {
    throw new ActionError("PACK_NOT_FOUND");
  }
  return `/api/v1/rules/packs/${namespace}/${name}/versions`;
}

export function assertVersion(version: unknown): asserts version is number {
  if (
    typeof version !== "number" ||
    !Number.isInteger(version) ||
    version < 1 ||
    version > 1_000_000
  ) {
    throw new ActionError("PACK_NOT_FOUND");
  }
}

export function brandQuery(brandId: unknown): string {
  if (brandId === undefined || brandId === null) return "";
  if (typeof brandId !== "string" || !BRAND_ID_PATTERN.test(brandId)) {
    throw new ActionError("VALIDATION_ERROR", "Invalid brand id", {
      field: "brandId",
    });
  }
  return `?brandId=${encodeURIComponent(brandId)}`;
}

function invalidReason(ruleId: string, reasonId: string): never {
  throw new ActionError("CONFIRMATION_REASON_INVALID", "Invalid confirmation", {
    ruleId,
    reasonId,
  });
}

/**
 * Whitelists one MAJOR confirmation (FR-047): pack reason id, or "other" with
 * 10 to 300 characters. Reason text is kept for any reason id (pack reasons
 * listed in the finding's `confirmReasonsRequiringText` need it); the api
 * checks the reason and the required text against the rule again.
 */
export function sanitizeConfirmation(input: unknown): ConfirmFindingRequest {
  const raw = (input ?? {}) as Record<string, unknown>;
  if (typeof raw.ruleId !== "string" || !RULE_ID_PATTERN.test(raw.ruleId)) {
    throw new ActionError("VALIDATION_ERROR", "Invalid rule id", {
      field: "ruleId",
    });
  }
  const ruleId = raw.ruleId;
  if (
    typeof raw.findingFingerprint !== "string" ||
    !FINGERPRINT_PATTERN.test(raw.findingFingerprint)
  ) {
    throw new ActionError("FINDING_NOT_OPEN", "Invalid fingerprint", {
      ruleId,
    });
  }
  const reasonId = typeof raw.reasonId === "string" ? raw.reasonId : "";
  if (!REASON_ID_PATTERN.test(reasonId)) invalidReason(ruleId, reasonId);
  const out: ConfirmFindingRequest = {
    ruleId,
    findingFingerprint: raw.findingFingerprint,
    reasonId,
  };
  const text = typeof raw.reasonText === "string" ? raw.reasonText.trim() : "";
  if (text) {
    if (
      text.length < REASON_TEXT_LIMITS.min ||
      text.length > REASON_TEXT_LIMITS.max
    ) {
      invalidReason(ruleId, reasonId);
    }
    out.reasonText = text;
  } else if (reasonId === OTHER_REASON_ID) {
    invalidReason(ruleId, reasonId);
  }
  return out;
}

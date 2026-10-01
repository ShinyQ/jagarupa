import type { DisplayFinding } from "@/lib/types/rules";

/** Stable key of a finding for its confirmation: the fingerprint, else rule and field (006 shape). */
export function findingKey(finding: DisplayFinding): string {
  return finding.fingerprint ?? `${finding.ruleId}:${finding.field}`;
}

import { ActionError } from "@/lib/actions/action-result";
import { EVIDENCE_REF_MAX_LENGTH, VERDICT_ID_PATTERN } from "@/lib/types/guardian";

/** Relative evidence path (`runs/<runId>/guardian/<verdictId>/<file>`); the api re-checks ownership. */
const EVIDENCE_REF_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._/-]*$/;

export function assertVerdictId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !VERDICT_ID_PATTERN.test(id)) {
    throw new ActionError("GUARDIAN_EVIDENCE_NOT_FOUND");
  }
}

export function assertEvidenceRef(ref: unknown): asserts ref is string {
  if (
    typeof ref !== "string" ||
    ref.length > EVIDENCE_REF_MAX_LENGTH ||
    !EVIDENCE_REF_PATTERN.test(ref) ||
    ref.split("/").some((part) => part === "" || part === "." || part === "..")
  ) {
    throw new ActionError("GUARDIAN_EVIDENCE_NOT_FOUND");
  }
}

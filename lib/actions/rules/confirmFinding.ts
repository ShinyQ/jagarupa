"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  ConfirmFindingRequest,
  RuleConfirmation,
} from "@/lib/types/rules";

import {
  assertRunId,
  JSON_HEADERS,
  sanitizeConfirmation,
} from "./rules.service";

/**
 * Records the owner's confirmation of an open MAJOR finding of a run (FR-046
 * to FR-050). Refused for demo sessions (`DEMO_READ_ONLY`, FR-066); BLOCKER
 * findings come back as `RULE_NOT_OVERRIDABLE`.
 */
export async function confirmFinding(
  runId: string,
  request: ConfirmFindingRequest,
): Promise<ActionResult<RuleConfirmation>> {
  return withActionResult(async () => {
    assertRunId(runId);
    const body = sanitizeConfirmation(request);
    return apiJson<RuleConfirmation>(
      `/api/v1/runs/${runId}/rules/confirmations`,
      {
        method: "POST",
        headers: JSON_HEADERS,
        body: JSON.stringify(body),
      },
    );
  });
}

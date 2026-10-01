"use server";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import {
  GATE_ID_PATTERN,
  type HumanLabelInput,
  RESULT_ID_PATTERN,
} from "@/lib/types/eval";

import { assertPattern, jsonInit, opsJson } from "./ops-api";

const MAX_GATES = 10;

/** Store one human pass or fail label, with optional hard gate labels (FR-026). */
export async function addHumanLabel(
  resultId: string,
  input: HumanLabelInput,
): Promise<ActionResult<{ resultId: string }>> {
  return withActionResult(async () => {
    const id = assertPattern(resultId, RESULT_ID_PATTERN);
    if (typeof input?.pass !== "boolean") throw new ActionError("VALIDATION_ERROR");
    const hardGates = (input.hardGates ?? []).slice(0, MAX_GATES);
    for (const gate of hardGates) {
      if (
        !GATE_ID_PATTERN.test(gate.gateId) ||
        (gate.result !== "pass" && gate.result !== "fail")
      ) {
        throw new ActionError("VALIDATION_ERROR");
      }
    }
    const body: HumanLabelInput = { pass: input.pass };
    if (hardGates.length > 0) body.hardGates = hardGates;
    await opsJson<unknown>(
      `/api/v1/ops/eval/results/${encodeURIComponent(id)}/labels`,
      jsonInit("POST", body),
    );
    return { resultId: id };
  });
}

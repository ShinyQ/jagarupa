"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type {
  EvalRunAccepted,
  EvalSuite,
  StartEvalRunInput,
} from "@/lib/types/eval";

import { jsonInit, opsJson } from "./ops-api";

const SUITES: readonly EvalSuite[] = ["full", "must_refuse"];
const DATASET_VERSION = /^v[0-9]+$/;

/** Start a full or must-refuse eval run; the api answers 202 (FR-008). */
export async function startEvalRun(
  input: StartEvalRunInput,
): Promise<ActionResult<EvalRunAccepted>> {
  return withActionResult(async () => {
    if (!SUITES.includes(input.suite)) throw new ActionError("VALIDATION_ERROR");
    const body: StartEvalRunInput = { suite: input.suite };
    if (input.datasetVersion) {
      if (!DATASET_VERSION.test(input.datasetVersion)) {
        throw new ActionError("EVAL_DATASET_UNKNOWN");
      }
      body.datasetVersion = input.datasetVersion;
    }
    const accepted = await opsJson<EvalRunAccepted>(
      "/api/v1/ops/eval/runs",
      jsonInit("POST", body),
    );
    revalidatePath("/ops/eval");
    return accepted;
  });
}

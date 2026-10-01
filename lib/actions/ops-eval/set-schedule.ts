"use server";

import { revalidatePath } from "next/cache";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { EvalSchedule } from "@/lib/types/eval";

import { jsonInit, opsJson } from "./ops-api";

/** Pause or resume the weekly eval schedule. */
export async function setEvalSchedule(
  paused: boolean,
): Promise<ActionResult<EvalSchedule>> {
  return withActionResult(async () => {
    const schedule = await opsJson<EvalSchedule>(
      "/api/v1/ops/eval/schedule",
      jsonInit("PUT", { paused: paused === true }),
    );
    revalidatePath("/ops/eval");
    return schedule;
  });
}

"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  type CreateRunRequest,
  type Run,
  type RunAccepted,
  RUN_ID_PATTERN,
  type RunList,
  type SelfTestInput,
} from "./runs.types";

function assertRunId(runId: string): void {
  if (!RUN_ID_PATTERN.test(runId)) throw new ActionError("NOT_FOUND");
}

function clampInt(value: unknown, min: number, max: number, fallback: number) {
  const n = typeof value === "number" ? Math.round(value) : Number.NaN;
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

/** Start a self-test run for the active tenant; the api answers 202 (FR-037). */
export async function startSelfTestRun(
  input: SelfTestInput,
): Promise<ActionResult<RunAccepted>> {
  return withActionResult(async () => {
    const body: CreateRunRequest = {
      kind: "self_test",
      input: {
        durationSeconds: clampInt(input.durationSeconds, 5, 900, 30),
        intervalSeconds: clampInt(input.intervalSeconds, 1, 30, 5),
        ...(input.note?.trim() ? { note: input.note.trim().slice(0, 200) } : {}),
      },
    };
    const accepted = await apiJson<RunAccepted>("/api/v1/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    revalidatePath("/app", "layout");
    return accepted;
  });
}

export async function getRun(runId: string): Promise<ActionResult<Run>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<Run>(`/api/v1/runs/${runId}`);
  });
}

export async function listRuns(limit = 20): Promise<ActionResult<Run[]>> {
  return withActionResult(async () => {
    const safeLimit = clampInt(limit, 1, 50, 20);
    const list = await apiJson<RunList>(`/api/v1/runs?limit=${safeLimit}`);
    return list.items;
  });
}

export async function cancelRun(runId: string): Promise<ActionResult<Run>> {
  return withActionResult(async () => {
    assertRunId(runId);
    const run = await apiJson<Run>(`/api/v1/runs/${runId}/cancel`, {
      method: "POST",
    });
    revalidatePath("/app", "layout");
    return run;
  });
}

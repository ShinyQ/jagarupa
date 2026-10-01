"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import {
  CALIBRATION_IMAGE_ID_PATTERN,
  CALIBRATION_SET_ID_PATTERN,
  type CalibrationSet,
  EVAL_RUN_ID_PATTERN,
  GATE_ID_PATTERN,
  type GateLabel,
  type HarvestInput,
} from "@/lib/types/eval";

import { assertPattern, clampInt, jsonInit, opsJson } from "./ops-api";

const PAGE = "/ops/eval/calibration";

function setPath(setId: string, suffix = ""): string {
  return `/api/v1/ops/calibration/sets/${assertPattern(setId, CALIBRATION_SET_ID_PATTERN)}${suffix}`;
}

/** calibration-set.v1 summaries (FR-062). */
export async function listCalibrationSets(): Promise<ActionResult<CalibrationSet[]>> {
  return withActionResult(async () => {
    const res = await opsJson<{ items: CalibrationSet[] } | CalibrationSet[]>(
      "/api/v1/ops/calibration/sets",
    );
    return Array.isArray(res) ? res : (res?.items ?? []);
  });
}

/** Create a new calibration set (or a new version of an existing id). */
export async function createCalibrationSet(
  setId: string,
): Promise<ActionResult<{ setId: string }>> {
  return withActionResult(async () => {
    const id = setId?.trim().toLowerCase() ?? "";
    if (!CALIBRATION_SET_ID_PATTERN.test(id)) throw new ActionError("VALIDATION_ERROR");
    await opsJson<unknown>("/api/v1/ops/calibration/sets", jsonInit("POST", { setId: id }));
    revalidatePath(PAGE);
    return { setId: id };
  });
}

/** Copy raw generations and fidelity pairs from a completed eval run. */
export async function harvestCalibrationImages(
  setId: string,
  input: HarvestInput,
): Promise<ActionResult<{ setId: string }>> {
  return withActionResult(async () => {
    const evalRunId = assertPattern(input.evalRunId?.trim() ?? "", EVAL_RUN_ID_PATTERN);
    await opsJson<unknown>(
      setPath(setId, "/harvest"),
      jsonInit("POST", {
        evalRunId,
        maxGenerated: clampInt(input.maxGenerated, 0, 60, 60),
        maxPairs: clampInt(input.maxPairs, 0, 40, 40),
      }),
    );
    revalidatePath(PAGE);
    return { setId };
  });
}

/** Label the hard gates of one calibration image (2 independent labels per image). */
export async function labelCalibrationImage(
  setId: string,
  imageId: string,
  gates: GateLabel[],
): Promise<ActionResult<{ imageId: string }>> {
  return withActionResult(async () => {
    const image = assertPattern(imageId, CALIBRATION_IMAGE_ID_PATTERN);
    const clean = (gates ?? []).slice(0, 10);
    if (
      clean.length === 0 ||
      clean.some(
        (g) =>
          !GATE_ID_PATTERN.test(g.gateId) ||
          (g.result !== "pass" && g.result !== "fail"),
      )
    ) {
      throw new ActionError("VALIDATION_ERROR");
    }
    await opsJson<unknown>(
      setPath(setId, `/images/${image}/labels`),
      jsonInit("POST", { gates: clean }),
    );
    revalidatePath(PAGE);
    return { imageId: image };
  });
}

/** Export the manifest in the 007 calibration format. */
export async function exportCalibrationSet(
  setId: string,
): Promise<ActionResult<{ manifestPath: string | null }>> {
  return withActionResult(async () => {
    const res = await opsJson<{ manifestPath?: string } | undefined>(
      setPath(setId, "/export"),
      jsonInit("POST"),
    );
    revalidatePath(PAGE);
    return { manifestPath: res?.manifestPath ?? null };
  });
}

"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { RunAccepted } from "@/lib/actions/runs/runs.types";
import { apiJson } from "@/lib/api-client";
import {
  ENGINE_ID_PATTERN,
  type ImageProbeInput,
  PROBE_RATIOS,
  PROBE_SCENE_ID_PATTERN,
} from "@/lib/types/images";

/** Start an `image_probe` run for one engine, scene and ratio (FR-057, FR-058). */
export async function startEngineProbe(
  input: ImageProbeInput,
): Promise<ActionResult<RunAccepted>> {
  return withActionResult(async () => {
    if (!ENGINE_ID_PATTERN.test(input?.engineId ?? "")) {
      throw new ActionError("ENGINE_NOT_ALLOWED", "ENGINE_NOT_ALLOWED", {
        reason: "unknown_engine",
      });
    }
    if (
      !PROBE_SCENE_ID_PATTERN.test(input.sceneId ?? "") ||
      !PROBE_RATIOS.includes(input.ratio)
    ) {
      throw new ActionError("PROBE_SCENE_UNKNOWN");
    }
    const body = {
      kind: "image_probe" as const,
      input: {
        engineId: input.engineId,
        sceneId: input.sceneId,
        ratio: input.ratio,
        ...(typeof input.allowFallback === "boolean"
          ? { allowFallback: input.allowFallback }
          : {}),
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

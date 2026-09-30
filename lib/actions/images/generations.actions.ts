"use server";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import { apiJson } from "@/lib/api-client";
import {
  GENERATION_ID_PATTERN,
  type GenerationLinkVariant,
  type GenerationList,
  type GenerationSummary,
  type ReadLink,
} from "@/lib/types/images";

const VARIANTS: readonly GenerationLinkVariant[] = ["fit", "raw", "partial"];

/** Generation summaries of a run owned by the active tenant. */
export async function listRunGenerations(
  runId: string,
): Promise<ActionResult<GenerationSummary[]>> {
  return withActionResult(async () => {
    if (!RUN_ID_PATTERN.test(runId)) throw new ActionError("NOT_FOUND");
    const list = await apiJson<GenerationList>(
      `/api/v1/runs/${runId}/generations`,
    );
    return list.items;
  });
}

/** Short-lived read link for the fitted, raw or partial image of a generation. */
export async function getGenerationLink(
  generationId: string,
  variant: GenerationLinkVariant = "fit",
  index?: number,
): Promise<ActionResult<ReadLink>> {
  return withActionResult(async () => {
    if (!GENERATION_ID_PATTERN.test(generationId) || !VARIANTS.includes(variant)) {
      throw new ActionError("NOT_FOUND");
    }
    const query = new URLSearchParams({ variant });
    if (variant === "partial") {
      if (typeof index !== "number" || !Number.isInteger(index) || index < 0 || index > 2) {
        throw new ActionError("NOT_FOUND");
      }
      query.set("index", String(index));
    }
    return apiJson<ReadLink>(
      `/api/v1/generations/${generationId}/link?${query.toString()}`,
    );
  });
}

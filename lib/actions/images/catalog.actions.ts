"use server";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  EstimateList,
  ImageEngineList,
  ProbeSceneList,
  RenderPlanInput,
  RenderTarget,
} from "@/lib/types/images";

const RATIO_PATTERN = /^[0-9]+(\.[0-9]+)?:[0-9]+(\.[0-9]+)?$/;

function intIn(value: unknown, min: number, max: number): number | null {
  if (typeof value !== "number" || !Number.isInteger(value)) return null;
  return value >= min && value <= max ? value : null;
}

function sanitizeTarget(input: RenderTarget): RenderTarget {
  const width = intIn(input?.width, 64, 4000);
  const height = intIn(input?.height, 64, 4000);
  if (typeof input?.ratio !== "string" || !RATIO_PATTERN.test(input.ratio) || width === null || height === null) {
    throw new ActionError("IMAGE_PLAN_INVALID");
  }
  const target: RenderTarget = { ratio: input.ratio, width, height };
  const genWidth = intIn(input.genWidth, 64, 4000);
  const genHeight = intIn(input.genHeight, 64, 4000);
  if (genWidth !== null) target.genWidth = genWidth;
  if (genHeight !== null) target.genHeight = genHeight;
  return target;
}

function sanitizePlan(input: RenderPlanInput): RenderPlanInput {
  const targets = Array.isArray(input?.targets) ? input.targets : [];
  if (targets.length < 1 || targets.length > 8) {
    throw new ActionError("IMAGE_PLAN_INVALID");
  }
  const plan: RenderPlanInput = { targets: targets.map(sanitizeTarget) };
  const drafts = intIn(input.draftsPerTarget, 0, 4);
  const finals = intIn(input.finalsPerTarget, 0, 4);
  const refs = intIn(input.referenceImages, 0, 16);
  if (drafts !== null) plan.draftsPerTarget = drafts;
  if (finals !== null) plan.finalsPerTarget = finals;
  if (refs !== null) plan.referenceImages = refs;
  return plan;
}

/** Offered engines with allowed/default flags, availability and the default-plan estimate (FR-014). */
export async function getEngineCatalog(): Promise<ActionResult<ImageEngineList>> {
  return withActionResult(() =>
    apiJson<ImageEngineList>("/api/v1/image-engines"),
  );
}

/** Price a render plan for every offered engine (read-like, allowed for demo sessions). */
export async function estimateRenderPlan(
  input: RenderPlanInput,
): Promise<ActionResult<EstimateList>> {
  return withActionResult(async () => {
    const plan = sanitizePlan(input);
    return apiJson<EstimateList>("/api/v1/image-engines/estimate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(plan),
    });
  });
}

/** Fixed, text-free and people-free probe scenes (FR-057). */
export async function listProbeScenes(): Promise<ActionResult<ProbeSceneList>> {
  return withActionResult(() =>
    apiJson<ProbeSceneList>("/api/v1/image-engines/probe-scenes"),
  );
}

"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  CampaignRunAccepted,
  CreateCampaignRun,
} from "@/lib/types/campaign";

import { assertReplayId, JSON_HEADERS, sanitizeBrief } from "./campaign.service";

async function createRun(body: CreateCampaignRun): Promise<CampaignRunAccepted> {
  const accepted = await apiJson<CampaignRunAccepted>("/api/v1/runs", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(body),
  });
  revalidatePath("/app", "layout");
  return accepted;
}

/**
 * Start a campaign or a replay run (`POST /api/v1/runs`, 202). The request
 * mirrors the api body `{kind, input}` so the e2e quota guard can read the
 * run kind from the Server Action payload.
 */
export async function startCampaignRun(
  request: CreateCampaignRun,
): Promise<ActionResult<CampaignRunAccepted>> {
  return withActionResult(async () => {
    if (request?.kind === "campaign") {
      return createRun({ kind: "campaign", input: sanitizeBrief(request.input, false) });
    }
    if (request?.kind === "campaign_replay") {
      const replayId = request.input?.replayId;
      assertReplayId(replayId);
      return createRun({ kind: "campaign_replay", input: { replayId } });
    }
    throw new ActionError("VALIDATION_ERROR");
  });
}

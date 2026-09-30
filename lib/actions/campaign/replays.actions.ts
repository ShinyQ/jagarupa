"use server";

import { revalidatePath } from "next/cache";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson, internalFetch, toApiError } from "@/lib/api-client";
import type { PinRequest, Replay, ReplayList } from "@/lib/types/campaign";

import { assertReplayId, assertRunId, JSON_HEADERS } from "./campaign.service";

const REPLAYS_PATH = "/app/studio/replays";
const LABEL_MAX = 80;

/** Pinned replays of the active tenant (FR-067). */
export async function listCampaignReplays(): Promise<ActionResult<ReplayList>> {
  return withActionResult(() => apiJson<ReplayList>("/api/v1/campaigns/replays"));
}

/** Pin a completed campaign run as a replay (owner only, at most 5, refused for demo). */
export async function pinCampaignReplay(
  request: PinRequest,
): Promise<ActionResult<Replay>> {
  return withActionResult(async () => {
    assertRunId(request?.runId);
    const label =
      typeof request.label === "string"
        ? request.label.trim().slice(0, LABEL_MAX)
        : "";
    const body: PinRequest = { runId: request.runId, ...(label ? { label } : {}) };
    const replay = await apiJson<Replay>("/api/v1/campaigns/replays", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    revalidatePath(REPLAYS_PATH);
    return replay;
  });
}

/** Unpin a replay (owner only, refused for demo). */
export async function unpinCampaignReplay(
  replayId: string,
): Promise<ActionResult<{ removed: true }>> {
  return withActionResult(async () => {
    assertReplayId(replayId);
    const res = await internalFetch(`/api/v1/campaigns/replays/${replayId}`, {
      method: "DELETE",
      signal: AbortSignal.timeout(10_000),
    });
    if (!res.ok) throw await toApiError(res);
    await res.body?.cancel();
    revalidatePath(REPLAYS_PATH);
    return { removed: true as const };
  });
}

"use server";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type {
  LooksAiAnswer,
  RaterSegment,
  RatingInput,
  StudyChoice,
  StudySession,
} from "@/lib/types/eval";

import { studyJson } from "./study-api";

const CHOICES: readonly StudyChoice[] = ["left", "right", "tie"];
const ANSWERS: readonly LooksAiAnswer[] = ["ai", "real", "unsure"];
const SEGMENTS: readonly RaterSegment[] = ["umkm_seller", "instagram_user", "other"];
const ID = /^[A-Za-z0-9_-]{1,80}$/;

/** Store one pair answer immediately and return the next pair (FR-054). */
export async function submitRating(
  token: string,
  input: RatingInput,
): Promise<ActionResult<StudySession>> {
  return withActionResult(async () => {
    if (
      !ID.test(input?.pairId ?? "") ||
      !CHOICES.includes(input.choice) ||
      !Array.isArray(input.looksAi) ||
      input.looksAi.length > 2 ||
      input.looksAi.some((a) => !ID.test(a.stimulusId) || !ANSWERS.includes(a.answer)) ||
      (input.segment !== undefined && !SEGMENTS.includes(input.segment))
    ) {
      throw new ActionError("VALIDATION_ERROR");
    }
    const body: RatingInput = {
      pairId: input.pairId,
      choice: input.choice,
      looksAi: input.looksAi.map((a) => ({ stimulusId: a.stimulusId, answer: a.answer })),
      ...(input.segment ? { segment: input.segment } : {}),
    };
    return studyJson<StudySession>("/api/v1/study/ratings", token, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  });
}

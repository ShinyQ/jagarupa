"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { StudySession } from "@/lib/types/eval";

import { studyJson } from "./study-api";

/** The rater's current pair and progress (resume from the same link, FR-054). */
export async function getStudySession(
  token: string,
): Promise<ActionResult<StudySession>> {
  return withActionResult(() =>
    studyJson<StudySession>("/api/v1/study/session", token),
  );
}

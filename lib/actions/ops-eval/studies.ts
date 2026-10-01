"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import {
  type CreateStudyInput,
  EVAL_RUN_ID_PATTERN,
  type IssuedInvites,
  RATER_ID_PATTERN,
  type StudyDoc,
  STUDY_ID_PATTERN,
  type StudySummary,
} from "@/lib/types/eval";

import { assertPattern, clampInt, jsonInit, opsJson } from "./ops-api";

const TITLE_MAX = 80;

function studyPath(studyId: string, suffix = ""): string {
  return `/api/v1/ops/studies/${assertPattern(studyId, STUDY_ID_PATTERN)}${suffix}`;
}

function refresh(studyId?: string) {
  revalidatePath("/ops/eval/studies");
  if (studyId) revalidatePath(`/ops/eval/studies/${studyId}`);
}

/** Studies without arm mapping details (FR-051). */
export async function listStudies(): Promise<ActionResult<StudySummary[]>> {
  return withActionResult(async () => {
    const page = await opsJson<{ items: StudySummary[] }>("/api/v1/ops/studies");
    return page.items;
  });
}

/** Create a draft study from a completed full-suite eval run (FR-051). */
export async function createStudy(
  input: CreateStudyInput,
): Promise<ActionResult<{ studyId: string | null }>> {
  return withActionResult(async () => {
    const title = input.title?.trim().slice(0, TITLE_MAX) ?? "";
    if (!title) throw new ActionError("VALIDATION_ERROR");
    const sourceEvalRunId = assertPattern(
      input.sourceEvalRunId?.trim() ?? "",
      EVAL_RUN_ID_PATTERN,
    );
    const created = await opsJson<{ studyId?: string } | undefined>(
      "/api/v1/ops/studies",
      jsonInit("POST", { title, sourceEvalRunId }),
    );
    refresh();
    return { studyId: created?.studyId ?? null };
  });
}

/** preference-study.v1 document with stimulus read links. */
export async function getStudy(studyId: string): Promise<ActionResult<StudyDoc>> {
  return withActionResult(() => opsJson<StudyDoc>(studyPath(studyId)));
}

/** Generate the raw gpt-image-2 arm for briefs that lack it (202). */
export async function generateRawBaseline(
  studyId: string,
): Promise<ActionResult<{ studyId: string }>> {
  return withActionResult(async () => {
    await opsJson<unknown>(studyPath(studyId, "/baseline"), jsonInit("POST"));
    refresh(studyId);
    return { studyId };
  });
}

/** Open a complete draft study for rating. */
export async function openStudy(
  studyId: string,
): Promise<ActionResult<{ studyId: string }>> {
  return withActionResult(async () => {
    await opsJson<unknown>(studyPath(studyId, "/open"), jsonInit("POST"));
    refresh(studyId);
    return { studyId };
  });
}

/** Close an open study and compute its results (FR-055). */
export async function closeStudy(
  studyId: string,
): Promise<ActionResult<{ studyId: string }>> {
  return withActionResult(async () => {
    await opsJson<unknown>(studyPath(studyId, "/close"), jsonInit("POST"));
    refresh(studyId);
    return { studyId };
  });
}

/** Issue rater invite links; the links are returned once and never stored by the web (FR-053). */
export async function issueInvites(
  studyId: string,
  input: { count: number; validDays?: number },
): Promise<ActionResult<IssuedInvites>> {
  return withActionResult(async () => {
    const body = {
      count: clampInt(input.count, 1, 30, 1),
      validDays: clampInt(input.validDays, 1, 30, 14),
    };
    const issued = await opsJson<IssuedInvites>(
      studyPath(studyId, "/invites"),
      jsonInit("POST", body),
    );
    refresh(studyId);
    return issued;
  });
}

/** Revoke one rater invite link. */
export async function revokeInvite(
  studyId: string,
  raterId: string,
): Promise<ActionResult<{ raterId: string }>> {
  return withActionResult(async () => {
    const rater = assertPattern(raterId, RATER_ID_PATTERN);
    await opsJson<unknown>(
      studyPath(studyId, `/invites/${rater}/revoke`),
      jsonInit("POST"),
    );
    refresh(studyId);
    return { raterId: rater };
  });
}

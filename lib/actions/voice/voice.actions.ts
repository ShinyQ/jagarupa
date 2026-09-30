"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { ApiError } from "@/lib/types/api";
import { apiJson } from "@/lib/api-client";
import {
  type FieldConfirmation,
  type TouchedField,
  VOICE_BRIEF_ID_PATTERN,
  VOICE_TRANSCRIPT_MAX,
  type VoiceBrief,
  type VoiceOptions,
} from "@/lib/types/voice";

const JSON_HEADERS = { "Content-Type": "application/json" };
// Mapping runs the Brief agent (Luna xhigh, fallback Sol) with a 60 s server budget.
const MAPPING_TIMEOUT_MS = 75_000;
const CONSENT_VERSION_PATTERN = /^voice-consent-[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}$/;
const FIELD_PATTERN = /^[a-zA-Z]{2,40}$/;

function assertVoiceBriefId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !VOICE_BRIEF_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

/** Voice availability for the caller (flag, consent, daily limit). Read. */
export async function getVoiceOptions(): Promise<ActionResult<VoiceOptions>> {
  return withActionResult(() => apiJson<VoiceOptions>("/api/v1/voice/options"));
}

/** Accept the current consent version (audited). Allowed for demo sessions. */
export async function acceptVoiceConsent(
  version: string,
  language: "id" | "en",
): Promise<ActionResult<{ accepted: true }>> {
  return withActionResult(async () => {
    if (!CONSENT_VERSION_PATTERN.test(version) || !["id", "en"].includes(language)) {
      throw new ActionError("VALIDATION_ERROR");
    }
    await apiJson<void>("/api/v1/voice/consent", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ version, language }),
    });
    return { accepted: true as const };
  });
}

/** Withdraw consent; deletes the caller's drafts. Refused for demo sessions. */
export async function withdrawVoiceConsent(): Promise<ActionResult<{ withdrawn: true }>> {
  return withActionResult(async () => {
    await apiJson<void>("/api/v1/voice/consent", { method: "DELETE" });
    revalidatePath("/app/settings");
    return { withdrawn: true as const };
  });
}

/** The caller's newest open draft (resume banner); `null` when there is none. */
export async function getCurrentVoiceBrief(): Promise<ActionResult<VoiceBrief | null>> {
  return withActionResult(async () => {
    try {
      return await apiJson<VoiceBrief>("/api/v1/voice-briefs/current");
    } catch (error) {
      if (error instanceof ApiError && error.code === "NOT_FOUND") return null;
      throw error;
    }
  });
}

/** Accept the transcript, optionally edited (an edit re-screens it). */
export async function acceptVoiceTranscript(
  voiceBriefId: string,
  text: string,
): Promise<ActionResult<VoiceBrief>> {
  return withActionResult(async () => {
    assertVoiceBriefId(voiceBriefId);
    const clean = typeof text === "string" ? text.trim() : "";
    if (!clean || clean.length > VOICE_TRANSCRIPT_MAX) throw new ActionError("VALIDATION_ERROR");
    return apiJson<VoiceBrief>(`/api/v1/voice-briefs/${voiceBriefId}/transcript`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ text: clean }),
    });
  });
}

/** Map the screened transcript to brief fields (Brief agent + code validation). */
export async function mapVoiceBrief(
  voiceBriefId: string,
  touchedFields: TouchedField[],
): Promise<ActionResult<VoiceBrief>> {
  return withActionResult(async () => {
    assertVoiceBriefId(voiceBriefId);
    const touched = (Array.isArray(touchedFields) ? touchedFields : [])
      .filter((t) => FIELD_PATTERN.test(t?.field ?? "") && typeof t.value === "string")
      .slice(0, 30)
      .map((t) => ({ field: t.field, value: t.value.slice(0, 200) }));
    return apiJson<VoiceBrief>(`/api/v1/voice-briefs/${voiceBriefId}/mapping`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ touchedFields: touched }),
      signal: AbortSignal.timeout(MAPPING_TIMEOUT_MS),
    });
  });
}

/** Record confirmations or edits of highlighted fields. */
export async function confirmVoiceFields(
  voiceBriefId: string,
  items: FieldConfirmation[],
): Promise<ActionResult<VoiceBrief>> {
  return withActionResult(async () => {
    assertVoiceBriefId(voiceBriefId);
    const clean = (Array.isArray(items) ? items : [])
      .filter(
        (i) => FIELD_PATTERN.test(i?.field ?? "") && (i.action === "confirmed" || i.action === "edited"),
      )
      .slice(0, 30);
    if (clean.length === 0) throw new ActionError("VALIDATION_ERROR");
    return apiJson<VoiceBrief>(`/api/v1/voice-briefs/${voiceBriefId}/confirmations`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ items: clean }),
    });
  });
}

/** Discard a draft that is not used. */
export async function discardVoiceBrief(
  voiceBriefId: string,
): Promise<ActionResult<{ discarded: true }>> {
  return withActionResult(async () => {
    assertVoiceBriefId(voiceBriefId);
    await apiJson<void>(`/api/v1/voice-briefs/${voiceBriefId}`, { method: "DELETE" });
    return { discarded: true as const };
  });
}

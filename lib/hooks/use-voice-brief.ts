"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  acceptVoiceConsent,
  acceptVoiceTranscript,
  confirmVoiceFields,
  discardVoiceBrief,
  getVoiceOptions,
  mapVoiceBrief,
} from "@/lib/actions/voice/voice.actions";
import type {
  FieldConfirmation,
  TouchedField,
  VoiceBrief,
  VoiceLocale,
  VoiceOptions,
} from "@/lib/types/voice";
import { VOICE_LOCALE_STORAGE_KEY } from "@/lib/types/voice";
import { uploadType, voiceSupported } from "@/lib/voice/format";
// The recorder is loaded on the first tap (keeps the Studio first load small).
import type { Recording, RecorderHandle } from "@/lib/voice/recorder";

/** Client states of the voice brief (015 data-model section 7). */
export type VoicePhase =
  | "idle"
  | "consent_needed"
  | "requesting_permission"
  | "denied"
  | "unsupported"
  | "disabled"
  | "recording"
  | "recorded"
  | "sending"
  | "transcribing"
  | "review"
  | "screening"
  | "blocked"
  | "mapping"
  | "applied"
  | "error";

const SAMPLE_CLIP_URL = "/demo/voice-sample-id.webm";
const TRANSCRIBING_AFTER_MS = 1_500;
const MIN_CLIP_MS = 1_000;

function readLocale(fallback: VoiceLocale): VoiceLocale {
  try {
    const stored = window.localStorage.getItem(VOICE_LOCALE_STORAGE_KEY);
    return stored === "id-ID" || stored === "en-US" ? stored : fallback;
  } catch {
    return fallback;
  }
}

function errorPayload(code: string, details?: Record<string, unknown>): ActionErrorPayload {
  return { code: code as ActionErrorPayload["code"], message: code, ...(details ? { details } : {}) };
}

/**
 * Voice brief state machine for the Studio (015 US1 to US7). The recording
 * lives only in memory (a ref) until the transcript is accepted, the draft is
 * discarded or the page is left. Upload goes to the BFF Route Handler; every
 * other step is a Server Action.
 */
export function useVoiceBrief({
  initialOptions,
  initialDraft,
  uiLocale,
}: {
  initialOptions: VoiceOptions | null;
  initialDraft: VoiceBrief | null;
  uiLocale: "id" | "en";
}) {
  const [options, setOptions] = useState<VoiceOptions | null>(initialOptions);
  const [phase, setPhase] = useState<VoicePhase>("idle");
  const [draft, setDraft] = useState<VoiceBrief | null>(null);
  const [resumable, setResumable] = useState<VoiceBrief | null>(initialDraft);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [level, setLevel] = useState(0);
  const [supported, setSupported] = useState(true);
  const [spokenLocale, setSpokenLocaleState] = useState<VoiceLocale>(
    uiLocale === "en" ? "en-US" : "id-ID",
  );
  const [interrupted, setInterrupted] = useState(false);
  const clipRef = useRef<Recording | null>(null);
  const [hasClip, setHasClip] = useState(false);
  const [resent, setResent] = useState(false);
  const clientIdRef = useRef<string | null>(null);
  const handleRef = useRef<RecorderHandle | null>(null);
  const resentRef = useRef(false);

  const setClip = useCallback((clip: Recording | null) => {
    clipRef.current = clip;
    setHasClip(clip !== null);
  }, []);

  useEffect(() => {
    setSupported(voiceSupported());
    setSpokenLocaleState(readLocale(uiLocale === "en" ? "en-US" : "id-ID"));
  }, [uiLocale]);

  useEffect(() => () => handleRef.current?.cancel(), []);

  const setSpokenLocale = useCallback((locale: VoiceLocale) => {
    setSpokenLocaleState(locale);
    try {
      window.localStorage.setItem(VOICE_LOCALE_STORAGE_KEY, locale);
    } catch {
      // Private mode: the choice lasts for this page only.
    }
  }, []);

  const refreshOptions = useCallback(async () => {
    const result = await getVoiceOptions();
    if (result.ok) setOptions(result.data);
  }, []);

  const fail = useCallback((payload: ActionErrorPayload) => {
    setError(payload);
    setPhase("error");
    if (payload.code === "VOICE_LIMIT_REACHED" || payload.code === "VOICE_DISABLED") {
      void refreshOptions();
    }
  }, [refreshOptions]);

  const upload = useCallback(
    async (clip: Recording, opts: { sample?: boolean; replaces?: string; locale?: VoiceLocale } = {}) => {
      setError(null);
      setPhase("sending");
      const timer = window.setTimeout(() => setPhase("transcribing"), TRANSCRIBING_AFTER_MS);
      const locale = opts.locale ?? spokenLocale;
      clientIdRef.current = clientIdRef.current ?? crypto.randomUUID();
      const query = new URLSearchParams({ locale, clientRequestId: clientIdRef.current });
      if (opts.sample) query.set("sample", "true");
      if (opts.replaces) query.set("replaces", opts.replaces);
      try {
        const res = await fetch(`/api/v1/voice-briefs?${query.toString()}`, {
          method: "POST",
          headers: { "Content-Type": uploadType(clip.blob.type, clip.mime) },
          body: clip.blob,
        });
        const body = (await res.json().catch(() => null)) as
          | VoiceBrief
          | { error?: { code?: string; details?: Record<string, unknown> } }
          | null;
        if (!res.ok || !body || "error" in body) {
          const err = body && "error" in body ? body.error : undefined;
          fail(errorPayload(err?.code ?? "INTERNAL_ERROR", err?.details));
          return;
        }
        const next = body as VoiceBrief;
        clientIdRef.current = null;
        setDraft(next);
        setResumable(null);
        setPhase(next.status === "blocked" ? "blocked" : "review");
        void refreshOptions();
      } catch {
        fail(errorPayload("INTERNAL_ERROR"));
      } finally {
        window.clearTimeout(timer);
      }
    },
    [fail, refreshOptions, spokenLocale],
  );

  const begin = useCallback(async () => {
    setError(null);
    setInterrupted(false);
    if (!supported) {
      setPhase("unsupported");
      return;
    }
    if (!options || options.disabledReason === "feature_off" || options.disabledReason === "limit_reached") {
      setPhase("disabled");
      return;
    }
    if (!options.consent.accepted) {
      setPhase("consent_needed");
      return;
    }
    setPhase("requesting_permission");
    const { RecorderError, startRecording } = await import("@/lib/voice/recorder");
    try {
      handleRef.current = await startRecording({
        maxSeconds: options.maxSeconds,
        onLevel: setLevel,
        onTick: setElapsedMs,
        onStop: (recording, reason) => {
          handleRef.current = null;
          setLevel(0);
          if (!recording || reason === "cancelled") {
            setPhase("idle");
            return;
          }
          if (recording.durationMs < MIN_CLIP_MS) {
            fail(errorPayload("VOICE_TOO_SHORT"));
            return;
          }
          setClip(recording);
          clientIdRef.current = null;
          if (reason === "interrupted") {
            setInterrupted(true);
            setPhase("recorded");
            return;
          }
          void upload(recording);
        },
      });
      setElapsedMs(0);
      setPhase("recording");
    } catch (err) {
      const kind = err instanceof RecorderError ? err.kind : "unsupported";
      setPhase(kind === "denied" ? "denied" : kind === "unsupported" ? "unsupported" : "error");
      if (kind === "no_device") setError(errorPayload("VOICE_NO_SPEECH"));
    }
  }, [fail, options, supported, upload]);

  const stop = useCallback(() => handleRef.current?.stop(), []);
  const cancel = useCallback(() => {
    handleRef.current?.cancel();
    setClip(null);
    setPhase("idle");
  }, []);

  const sendRecorded = useCallback(() => {
    if (clipRef.current) void upload(clipRef.current);
  }, [upload]);

  const retry = useCallback(() => {
    if (clipRef.current) void upload(clipRef.current);
    else setPhase("idle");
  }, [upload]);

  const acceptConsent = useCallback(
    async (language: "id" | "en") => {
      if (!options) return false;
      const result = await acceptVoiceConsent(options.consent.currentVersion, language);
      if (!result.ok) {
        fail(result.error);
        return false;
      }
      await refreshOptions();
      setPhase("idle");
      return true;
    },
    [fail, options, refreshOptions],
  );

  const sendSample = useCallback(async () => {
    try {
      const res = await fetch(SAMPLE_CLIP_URL);
      const blob = await res.blob();
      const clip: Recording = { blob, mime: blob.type || "audio/webm", durationMs: 0 };
      setClip(clip);
      clientIdRef.current = null;
      await upload(clip, { sample: true, locale: "id-ID" });
    } catch {
      fail(errorPayload("INTERNAL_ERROR"));
    }
  }, [fail, upload]);

  const resendOtherLocale = useCallback(async () => {
    if (!draft || !clipRef.current || resentRef.current) return;
    resentRef.current = true;
    setResent(true);
    const other: VoiceLocale = draft.spokenLocale === "id-ID" ? "en-US" : "id-ID";
    setSpokenLocale(other);
    clientIdRef.current = null;
    await upload(clipRef.current, { replaces: draft.voiceBriefId, locale: other });
  }, [draft, setSpokenLocale, upload]);

  /** "Pakai teks ini": accept (and re-screen when edited), then map to the form. */
  const accept = useCallback(
    async (text: string, touched: TouchedField[]): Promise<VoiceBrief | null> => {
      if (!draft) return null;
      setError(null);
      setPhase("screening");
      const screened = await acceptVoiceTranscript(draft.voiceBriefId, text);
      if (!screened.ok) {
        fail(screened.error);
        return null;
      }
      setDraft(screened.data);
      const status = screened.data.status;
      if (status === "blocked") {
        setPhase("blocked");
        return null;
      }
      if ((status === "mapped" || status === "confirmed") && screened.data.mapping) {
        // Unchanged text on an already mapped draft (for example after a resume).
        setPhase("applied");
        return screened.data;
      }
      if (status === "screen_unavailable") {
        const reason = screened.data.screening.reasonCode;
        fail(errorPayload(reason === "RULES_UNAVAILABLE" ? "RULES_UNAVAILABLE" : "G1_UNAVAILABLE"));
        return null;
      }
      if (status !== "screened" && status !== "map_failed") {
        fail(errorPayload("VOICE_BRIEF_STATE"));
        return null;
      }
      setPhase("mapping");
      const mapped = await mapVoiceBrief(draft.voiceBriefId, touched);
      if (!mapped.ok) {
        fail(mapped.error);
        return null;
      }
      setClip(null);
      setDraft(mapped.data);
      setPhase("applied");
      return mapped.data;
    },
    [draft, fail],
  );

  const confirm = useCallback(
    async (items: FieldConfirmation[]) => {
      if (!draft || items.length === 0) return;
      const result = await confirmVoiceFields(draft.voiceBriefId, items);
      if (result.ok) setDraft(result.data);
      else setError(result.error);
    },
    [draft],
  );

  const discard = useCallback(async () => {
    const target = draft ?? resumable;
    setClip(null);
    resentRef.current = false;
    setResent(false);
    setDraft(null);
    setResumable(null);
    setError(null);
    setPhase("idle");
    if (target && target.status !== "used") await discardVoiceBrief(target.voiceBriefId);
  }, [draft, resumable]);

  const resume = useCallback(() => {
    if (!resumable) return;
    setDraft(resumable);
    setResumable(null);
    const s = resumable.status;
    setPhase(s === "blocked" ? "blocked" : s === "mapped" || s === "confirmed" ? "applied" : "review");
  }, [resumable]);

  const reset = useCallback(() => {
    setError(null);
    setPhase("idle");
  }, []);

  return {
    options,
    phase,
    draft,
    resumable,
    error,
    elapsedMs,
    level,
    supported,
    spokenLocale,
    interrupted,
    hasClip,
    canResend: !!draft && !resent && hasClip,
    setSpokenLocale,
    begin,
    stop,
    cancel,
    sendRecorded,
    retry,
    acceptConsent,
    sendSample,
    resendOtherLocale,
    accept,
    confirm,
    discard,
    resume,
    reset,
  };
}

export type VoiceBriefController = ReturnType<typeof useVoiceBrief>;

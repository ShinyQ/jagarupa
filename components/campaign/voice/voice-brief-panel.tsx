"use client";

import { useEffect } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { useVoiceBrief } from "@/lib/hooks/use-voice-brief";
import type {
  FieldConfirmation,
  TouchedField,
  VoiceBrief,
  VoiceFieldName,
  VoiceLocale,
  VoiceOptions,
} from "@/lib/types/voice";
import { cn } from "@/lib/utils";

import { useCampaignText } from "../use-campaign-text";
import { ConsentSheet } from "./consent-sheet";
import { FieldChecks } from "./field-checks";
import { LevelMeter } from "./level-meter";
import { MicButton } from "./mic-button";
import { PermissionHelp } from "./permission-help";
import { ResumeBanner } from "./resume-banner";
import { SampleClipButton } from "./sample-clip-button";
import { TranscriptReview } from "./transcript-review";

const WARN_FROM_SECONDS = 50;

function clock(ms: number): string {
  const s = Math.floor(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * Voice brief ("Brief suara") above the Studio form (015 FR-001 to FR-006).
 * Voice only fills the structured 006 form; the typed form stays usable at all
 * times ("Ketik saja").
 */
export function VoiceBriefPanel({
  initialOptions,
  initialDraft,
  uiLocale,
  getTouched,
  onMapped,
  onDraftChange,
  bindConfirm,
  onApplySuggestion,
  onChooseProduct,
  onTypeInstead,
}: {
  initialOptions: VoiceOptions | null;
  initialDraft: VoiceBrief | null;
  uiLocale: "id" | "en";
  getTouched: () => TouchedField[];
  onMapped: (draft: VoiceBrief) => void;
  onDraftChange: (draft: VoiceBrief | null) => void;
  bindConfirm: (confirm: (items: FieldConfirmation[]) => Promise<void>) => void;
  onApplySuggestion: (field: VoiceFieldName) => void;
  onChooseProduct: (skuClusterId: string) => void;
  onTypeInstead: () => void;
}) {
  const voice = useVoiceBrief({ initialOptions, initialDraft, uiLocale });
  useEffect(() => onDraftChange(voice.draft), [voice.draft, onDraftChange]);
  useEffect(() => bindConfirm(voice.confirm), [voice.confirm, bindConfirm]);
  const onAccept = (text: string) => {
    void voice.accept(text, getTouched()).then((mapped) => {
      if (mapped?.mapping) onMapped(mapped);
    });
  };
  const onConfirm = (field: VoiceFieldName) => void voice.confirm([{ field, action: "confirmed" }]);
  const t = useTranslations("voice");
  const { errorText } = useCampaignText();
  const { options, phase, draft } = voice;

  if (!options || options.disabledReason === "feature_off") return null;

  if (!voice.supported) {
    return (
      <section className="rounded-lg border border-neutral-stroke2 bg-card p-3">
        <p className="text-body text-neutral-fg2">{t("unsupported")}</p>
      </section>
    );
  }

  const recording = phase === "recording";
  const busy = ["requesting_permission", "sending", "transcribing", "screening", "mapping"].includes(phase);
  const limitReached = options.disabledReason === "limit_reached";
  const seconds = Math.floor(voice.elapsedMs / 1000);
  const showReview = draft && ["review", "blocked", "screening", "mapping", "error"].includes(phase) && draft.status !== "used";
  const step =
    phase === "sending"
      ? t("steps.sending")
      : phase === "transcribing"
        ? t("steps.transcribing")
        : phase === "screening"
          ? t("steps.screening")
          : phase === "mapping"
            ? t("steps.mapping")
            : phase === "requesting_permission"
              ? t("steps.permission")
              : null;
  const errorCode = voice.error?.code;
  const retryable = errorCode === "SPEECH_UNAVAILABLE" || errorCode === "INTERNAL_ERROR";

  return (
    <section aria-labelledby="voice-title" className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-3 md:p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 id="voice-title" className="text-subtitle font-semibold text-neutral-fg1">
          {t("title")}
        </h2>
        <label className="flex items-center gap-1.5 text-caption text-neutral-fg2">
          {t("locale.label")}
          <select
            className="h-8 rounded-sm border border-neutral-stroke1 bg-card px-1.5 text-caption text-neutral-fg1 focus-ring"
            value={voice.spokenLocale}
            disabled={recording || busy}
            onChange={(e) => voice.setSpokenLocale(e.target.value as VoiceLocale)}
          >
            {options.locales.map((l) => (
              <option key={l} value={l}>
                {t(`locale.${l}`)}
              </option>
            ))}
          </select>
        </label>
      </div>

      {voice.resumable && phase === "idle" && !draft ? (
        <ResumeBanner onResume={voice.resume} onDiscard={() => void voice.discard()} />
      ) : null}

      {limitReached ? (
        <MessageBar intent="warning">{t("limitReached")}</MessageBar>
      ) : phase === "applied" && draft?.mapping ? null : (
        <div className="flex items-center gap-3">
          <MicButton
            recording={recording}
            busy={busy}
            disabled={phase === "recorded"}
            onStart={() => void voice.begin()}
            onStop={voice.stop}
          />
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            {recording ? (
              <>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-body text-neutral-fg1" aria-live="polite">
                    {clock(voice.elapsedMs)}
                  </span>
                  <LevelMeter level={voice.level} />
                </div>
                <p className={cn("text-caption", seconds >= WARN_FROM_SECONDS ? "text-status-warning-fg" : "text-neutral-fg3")}>
                  {seconds >= WARN_FROM_SECONDS
                    ? t("recording.limitSoon", { left: Math.max(0, options.maxSeconds - seconds) })
                    : t("recording.hint")}
                </p>
              </>
            ) : step ? (
              <p className="text-body text-neutral-fg1" aria-live="polite">
                {step}
              </p>
            ) : (
              <>
                <p className="text-body font-semibold text-neutral-fg1">{t("mic.hold")}</p>
                <p className="text-caption text-neutral-fg3">{t("mic.example")}</p>
              </>
            )}
          </div>
          {recording ? (
            <Button variant="outline" className="min-h-11" onClick={voice.cancel}>
              {t("recording.cancel")}
            </Button>
          ) : null}
        </div>
      )}

      {phase === "recorded" ? (
        <MessageBar
          intent="info"
          actions={
            <>
              <Button size="sm" variant="outline" onClick={voice.sendRecorded}>
                {t("interrupted.send")}
              </Button>
              <Button size="sm" variant="subtle" onClick={voice.cancel}>
                {t("interrupted.discard")}
              </Button>
            </>
          }
        >
          {t("interrupted.body")}
        </MessageBar>
      ) : null}

      {phase === "denied" ? <PermissionHelp onRetry={() => void voice.begin()} onType={onTypeInstead} /> : null}
      {phase === "unsupported" ? <MessageBar intent="warning">{t("unsupported")}</MessageBar> : null}
      {phase === "disabled" ? <MessageBar intent="warning">{t("disabled")}</MessageBar> : null}

      {phase === "error" && voice.error ? (
        <MessageBar
          intent="error"
          layout="multiline"
          actions={
            <>
              {retryable && voice.hasClip ? (
                <Button size="sm" variant="outline" onClick={voice.retry}>
                  {t("error.retry")}
                </Button>
              ) : (
                <Button size="sm" variant="outline" onClick={voice.reset}>
                  {t("error.again")}
                </Button>
              )}
              <Button size="sm" variant="subtle" onClick={onTypeInstead}>
                {t("typeInstead")}
              </Button>
            </>
          }
        >
          {errorText(voice.error.code) ?? t("error.generic")}
          {errorCode === "VOICE_NO_SPEECH" || errorCode === "VOICE_TOO_SHORT" ? ` ${t("error.tips")}` : ""}
        </MessageBar>
      ) : null}

      {showReview && draft ? (
        <TranscriptReview
          key={draft.voiceBriefId}
          draft={draft}
          busy={busy}
          canResend={voice.canResend}
          onAccept={onAccept}
          onRerecord={() => void voice.discard().then(() => voice.begin())}
          onDiscard={() => void voice.discard()}
          onResend={() => void voice.resendOtherLocale()}
        />
      ) : null}

      {phase === "applied" && draft?.mapping ? (
        <>
          <MessageBar intent={draft.mapping.openHighlights > 0 ? "warning" : "success"}>
            {draft.mapping.openHighlights > 0
              ? t("applied.check", { count: draft.mapping.openHighlights })
              : t("applied.done")}
          </MessageBar>
          <FieldChecks
            draft={draft}
            onConfirm={onConfirm}
            onApplySuggestion={onApplySuggestion}
            onChooseProduct={onChooseProduct}
          />
          <div className="flex flex-wrap gap-2">
            <Button variant="subtle" className="min-h-11" onClick={() => void voice.discard()}>
              {t("applied.discard")}
            </Button>
          </div>
        </>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {options.sampleAvailable && !recording && !busy && phase !== "applied" ? (
          <SampleClipButton disabled={limitReached} onPlay={() => void voice.sendSample()} />
        ) : null}
        <Button variant="link" className="min-h-11 px-0" onClick={onTypeInstead}>
          {t("typeInstead")}
        </Button>
      </div>

      <ConsentSheet
        open={phase === "consent_needed"}
        version={options.consent.currentVersion}
        speechLocation={options.speechLocationLabel}
        onAccept={voice.acceptConsent}
        onClose={voice.reset}
      />
    </section>
  );
}

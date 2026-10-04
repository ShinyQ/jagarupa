"use client";

import { type ReactNode, useState, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";

import {
  Ban,
  Check,
  ChevronDown,
  CircleStop,
  Hourglass,
  LoaderCircle,
  ShieldAlert,
  X,
} from "lucide-react";

import { EngineSwitchedEvent } from "@/components/images/timeline/engine-switched";
import { ImageGeneratedEvent } from "@/components/images/timeline/image-generated";
import { ImagePartialEvent } from "@/components/images/timeline/image-partial";
import { useEngineText } from "@/components/images/use-engine-text";
import { useCampaignText } from "@/components/campaign/use-campaign-text";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { cancelRun } from "@/lib/actions/runs/runs.actions";
import {
  type GuardrailBlockedData,
  isTerminalState,
  type ProgressData,
  type Run,
  type RunEvent,
  type RunState,
  type TerminalData,
  type WaitingQuotaData,
} from "@/lib/actions/runs/runs.types";
import { localizeError } from "@/lib/i18n/error-message";
import { formatTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { useRunEvents } from "@/lib/hooks/use-run-events";
import type { EventParams } from "@/lib/types/campaign";
import {
  ENGINE_LABEL_KEYS,
  type EngineSwitchedData,
  type ImageGeneratedData,
  type ImagePartialData,
} from "@/lib/types/images";

import { isCampaignKind, runKindKey } from "./run-kind-label";
import {
  durationParts,
  groupRunPhases,
  type PhaseStatus,
  type RunPhase,
  runDurationMs,
} from "./run-phases";
import { cn } from "@/lib/utils";

const STATE_BY_EVENT: Partial<Record<RunEvent["type"], RunState>> = {
  "run.accepted": "queued",
  "status.waiting_quota": "queued",
  "run.started": "running",
  "run.progress": "running",
  "image.partial": "running",
  "image.generated": "running",
  "image.engine_switched": "running",
  "guardrail.blocked": "blocked",
  "run.succeeded": "succeeded",
  "run.failed": "failed",
  "run.cancelled": "cancelled",
};

function deriveState(initial: RunState, events: RunEvent[]): RunState {
  let state = initial;
  for (const event of events) {
    if (event.type === "run.failed" || event.type === "run.cancelled") {
      const data = event.data as Partial<TerminalData>;
      state = data.state ?? STATE_BY_EVENT[event.type] ?? state;
    } else if (
      event.type === "status.waiting_quota" &&
      ((event.data as { resource?: string }).resource ?? "runs") !== "runs"
    ) {
      // Waiting for an image engine happens while the run is already running (005).
      continue;
    } else {
      state = STATE_BY_EVENT[event.type] ?? state;
    }
  }
  // A replayed history never moves a terminal run backwards.
  return isTerminalState(initial) && !isTerminalState(state) ? initial : state;
}

const PHASE_ICON: Record<PhaseStatus, { icon: typeof Check; className: string }> = {
  done: { icon: Check, className: "bg-teal-500 text-white" },
  active: { icon: LoaderCircle, className: "bg-clay-500 text-white" },
  pending: { icon: Check, className: "border-2 border-neutral-stroke1 bg-card text-transparent" },
  stopped: { icon: X, className: "bg-crimson text-white" },
};

/**
 * Live run timeline (US3, US7): the event log grouped into named phases with
 * durations, a status card (progress, queue, cancel) and the raw events
 * behind a "Show all events" disclosure.
 */
export function RunTimeline({
  run,
  canCancel,
}: {
  run: Run;
  canCancel: boolean;
}) {
  const t = useTranslations("runs");
  const te = useTranslations("errors");
  const tRoot = useTranslations();
  const { engineLabel } = useEngineText();
  const { messageFor } = useCampaignText();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const { events, lastSeq, status, errorCode } = useRunEvents(run.runId);
  const [cancelError, setCancelError] = useState<ActionErrorPayload | null>(
    null,
  );
  const [cancelling, startCancel] = useTransition();

  const state = deriveState(run.state, events);
  const terminal = isTerminalState(state);
  const lastEvent = events.at(-1);
  const waiting =
    !terminal && lastEvent?.type === "status.waiting_quota"
      ? (lastEvent.data as unknown as WaitingQuotaData)
      : null;
  const lastProgress = [...events]
    .reverse()
    .find((e) => e.type === "run.progress")?.data as ProgressData | undefined;
  const terminalEvent = events.find(
    (e) =>
      e.type === "run.succeeded" ||
      e.type === "run.failed" ||
      e.type === "run.cancelled",
  );
  const terminalData = terminalEvent?.data as TerminalData | undefined;
  const generatedIds = new Set(
    events
      .filter((e) => e.type === "image.generated")
      .map((e) => String(e.data.generationId ?? "")),
  );

  /** Engine id of a `status.waiting_quota` resource, when it names an image engine (005). */
  function waitingEngine(data: WaitingQuotaData): string | null {
    return data.resource && ENGINE_LABEL_KEYS[data.resource] ? data.resource : null;
  }

  function codeText(code: string | undefined) {
    return code && te.has(code) ? te(code) : null;
  }

  function describe(event: RunEvent): string {
    switch (event.type) {
      case "run.accepted": {
        const credits = Number(event.data.estimatedCredits ?? 0);
        return t("events.accepted", { credits });
      }
      case "run.started":
        return t("events.started");
      case "run.progress": {
        const data = event.data as unknown as ProgressData;
        if (data.messageKey && tRoot.has(data.messageKey)) {
          const params = { ...(data.params ?? {}) } as Record<string, string | number>;
          if (typeof params.engine === "string") {
            params.engine = engineLabel(params.engine);
          }
          return tRoot(data.messageKey, params);
        }
        return t("detail.progressFallback");
      }
      case "status.waiting_quota": {
        const data = event.data as unknown as WaitingQuotaData;
        const engine = waitingEngine(data);
        return engine
          ? tRoot("images.waiting.engine", {
              engine: engineLabel(engine),
              position: data.position,
            })
          : t("events.waitingQuota", { position: data.position });
      }
      case "guardrail.blocked": {
        const data = event.data as unknown as GuardrailBlockedData;
        const base = t("events.blocked", { stage: data.stage });
        const extra = codeText(data.reasonCode);
        return extra ? `${base}. ${extra}` : base;
      }
      case "run.succeeded":
      case "run.failed":
      case "run.cancelled": {
        const data = event.data as unknown as TerminalData;
        const key =
          event.type === "run.succeeded"
            ? "succeeded"
            : event.type === "run.failed"
              ? "failed"
              : "cancelled";
        const base = t(`events.${key}`);
        const extra = codeText(data.code);
        return extra ? `${base}. ${extra}` : base;
      }
      case "brandkit.section_ready": {
        const section = String(event.data.section ?? "");
        const key = `brand.section.${section}`;
        return t("events.brandSectionReady", {
          section: tRoot.has(key) ? tRoot(key) : section,
        });
      }
      default: {
        const key = typeof event.data.messageKey === "string" ? event.data.messageKey : undefined;
        return messageFor(key, event.data.params as EventParams | undefined, "runs.detail.progressFallback");
      }
    }
  }

  function renderEvent(event: RunEvent): ReactNode {
    switch (event.type) {
      case "image.partial": {
        const data = event.data as unknown as ImagePartialData;
        return (
          <ImagePartialEvent
            data={data}
            showImage={!generatedIds.has(data.generationId)}
          />
        );
      }
      case "image.generated":
        return (
          <ImageGeneratedEvent data={event.data as unknown as ImageGeneratedData} />
        );
      case "image.engine_switched":
        return (
          <EngineSwitchedEvent data={event.data as unknown as EngineSwitchedData} />
        );
      default:
        return describe(event);
    }
  }

  function onCancel() {
    setCancelError(null);
    startCancel(async () => {
      const result = await cancelRun(run.runId);
      if (!result.ok) setCancelError(result.error);
    });
  }

  const streamLabel =
    status === "live"
      ? t("detail.live")
      : status === "reconnecting" || status === "connecting"
        ? t("detail.reconnecting")
        : status === "closed"
          ? t("detail.closed")
          : null;

  function duration(ms: number | null): string | null {
    if (ms === null) return null;
    const { h, m, s } = durationParts(ms);
    if (h > 0) return t("phases.durationHours", { h, m });
    if (m > 0) return t("phases.durationMinutes", { m, s });
    return t("phases.durationSeconds", { s });
  }

  function count(phase: RunPhase, predicate: (e: RunEvent) => boolean): number {
    return phase.events.filter(predicate).length;
  }

  function phaseTitle(phase: RunPhase): string {
    if (phase.id === "done") {
      return state === "succeeded" || !terminal ? t("phases.done.title") : t(`state.${state}`);
    }
    if (phase.id === "work") return t(`phases.work.${runKindKey(run.kind)}`);
    return t(`phases.${phase.id}.title`);
  }

  function phaseNote(phase: RunPhase): string {
    switch (phase.id) {
      case "images": {
        const n = count(phase, (e) => e.type === "candidate.ready");
        return n > 0 ? t("phases.images.count", { count: n }) : t("phases.images.hint");
      }
      case "pick": {
        const received = phase.events.find((e) => e.type === "pick.received");
        if (!received) return t("phases.pick.hint");
        return received.data.auto ? t("phases.pick.auto") : t("phases.pick.manual");
      }
      case "check": {
        const n = count(phase, (e) => e.type === "guardian.verdict");
        return n > 0 ? t("phases.check.count", { count: n }) : t("phases.check.hint");
      }
      case "compose": {
        const n = count(
          phase,
          (e) => e.type === "composer.asset_ready" && e.data.status === "composed",
        );
        return n > 0 ? t("phases.compose.count", { count: n }) : t("phases.compose.hint");
      }
      case "work": {
        const assets = count(phase, (e) => e.type === "library.asset_processed");
        if (assets > 0) return t("phases.work.photos", { count: assets });
        const sections = count(phase, (e) => e.type === "brandkit.section_ready");
        if (sections > 0) return t("phases.work.sections", { count: sections });
        return t("phases.work.hint");
      }
      case "done": {
        if (!terminal) return t("phases.done.pending");
        const extra = terminalData?.code ? codeText(terminalData.code) : null;
        const credits = terminalData?.credits
          ? t("phases.done.credits", { count: terminalData.credits.actual })
          : null;
        return [extra, credits].filter(Boolean).join(" ") || t(`detail.verdict.${state as "succeeded"}.body`);
      }
      case "prepare":
        return isCampaignKind(run.kind) ? t("phases.prepare.hint") : t("phases.prepare.hintSystem");
      default:
        return t("phases.work.hint");
    }
  }

  const phases = groupRunPhases(run.kind, events, state);
  const total = terminal ? runDurationMs(events) : null;
  const endIcon = state === "blocked" ? ShieldAlert : state === "cancelled" ? Ban : null;
  const showStatus =
    !terminal || waiting || errorCode || cancelError || streamLabel === t("detail.reconnecting");

  return (
    <div className="flex flex-col gap-4">
      {showStatus ? (
        <Card className="flex flex-col gap-3 p-4 sm:p-5">
          <p className="text-body text-neutral-fg2" role="status" aria-live="polite">
            {streamLabel ?? t("detail.progressFallback")}
          </p>
          {!terminal && typeof lastProgress?.percent === "number" ? (
            <ProgressBar value={lastProgress.percent} aria-label={t("detail.progressFallback")} />
          ) : null}
          {waiting ? (
            <MessageBar
              intent="warning"
              icon={<Hourglass />}
              title={waitingEngine(waiting) ? tRoot("images.waiting.title") : t("detail.waitingQuota")}
            >
              {waitingEngine(waiting)
                ? tRoot("images.waiting.engine", {
                    engine: engineLabel(waitingEngine(waiting) ?? ""),
                    position: waiting.position,
                  })
                : t("detail.waitingPosition", { position: waiting.position })}
            </MessageBar>
          ) : null}
          {errorCode ? <MessageBar intent="error">{te(errorCode)}</MessageBar> : null}
          {cancelError ? (
            <MessageBar intent="error">{localizeError(te, cancelError)}</MessageBar>
          ) : null}
          {canCancel && !terminal ? (
            <Button
              type="button"
              variant="outline"
              size="lg"
              className="min-h-11 w-full sm:w-auto sm:self-start"
              disabled={cancelling}
              onClick={onCancel}
            >
              <CircleStop aria-hidden />
              {cancelling ? t("detail.cancelling") : t("detail.cancel")}
            </Button>
          ) : null}
        </Card>
      ) : null}

      <section aria-labelledby="run-phases-heading" className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="run-phases-heading" className="text-subtitle font-semibold text-neutral-fg1">
            {t("phases.heading")}
          </h2>
          {total !== null ? (
            <p className="text-caption text-neutral-fg3 metric">
              {t("phases.total", { duration: duration(total) ?? "" })}
            </p>
          ) : null}
        </div>
        {events.length === 0 && !errorCode ? (
          <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
            {t("detail.noEvents")}
          </p>
        ) : (
          <ol className="rounded-lg border border-neutral-stroke2 bg-card px-4 py-2 sm:px-5">
            {phases.map((phase, index) => {
              const last = index === phases.length - 1;
              const tone = PHASE_ICON[phase.status];
              const Icon = phase.id === "done" && phase.status === "stopped" && endIcon ? endIcon : tone.icon;
              const time = phase.id === "done" ? (phase.startTs ? formatTime(phase.startTs, locale) : null) : duration(phase.durationMs);
              return (
                <li key={phase.id} className="relative flex gap-3 py-3">
                  {!last ? (
                    <span
                      aria-hidden
                      className={cn(
                        "absolute top-11 bottom-[-0.75rem] left-[15px] w-0.5",
                        phase.status === "done" ? "bg-teal-500" : "bg-neutral-stroke2",
                      )}
                    />
                  ) : null}
                  <span
                    aria-hidden
                    className={cn("relative flex size-8 shrink-0 items-center justify-center rounded-full", tone.className)}
                  >
                    <Icon
                      strokeWidth={ICON_STROKE_BOLD}
                      className={cn(
                        "size-4",
                        phase.status === "active" && "animate-spin motion-reduce:animate-none",
                      )}
                    />
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-0.5 pt-1">
                    <div className="flex items-baseline justify-between gap-3">
                      <p
                        className={cn(
                          "min-w-0 text-body font-semibold",
                          phase.status === "pending" ? "text-neutral-fg3" : "text-neutral-fg1",
                        )}
                      >
                        {phaseTitle(phase)}
                        <span className="sr-only">{`, ${t(`phases.status.${phase.status}`)}`}</span>
                      </p>
                      {time ? (
                        <span className="shrink-0 text-caption text-neutral-fg2 metric">{time}</span>
                      ) : phase.status === "active" ? (
                        <span className="shrink-0 text-caption font-semibold text-brand-foreground">
                          {t("phases.status.active")}
                        </span>
                      ) : null}
                    </div>
                    <p className="text-caption text-neutral-fg2">{phaseNote(phase)}</p>
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </section>

      {events.length > 0 ? (
        <details aria-label={t("detail.timeline")} className="group rounded-lg border border-neutral-stroke2 bg-card">
          <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg px-4 py-2.5 text-body font-semibold text-neutral-fg1 focus-ring hover:bg-subtle-hover sm:px-5 [&::-webkit-details-marker]:hidden">
            <ChevronDown
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 shrink-0 text-neutral-fg2 transition-transform duration-150 ease-jr group-open:rotate-180 motion-reduce:transition-none"
            />
            <span className="flex-1">{t("detail.showAll", { count: events.length })}</span>
            {lastSeq > 0 ? (
              <span className="text-caption font-normal text-neutral-fg3 metric">
                {t("detail.lastSeq", { seq: lastSeq })}
              </span>
            ) : null}
          </summary>
          <ol className="divide-y divide-neutral-stroke2 border-t border-neutral-stroke2">
            {events.map((event) => (
              <li key={event.seq} className="flex items-start gap-3 px-4 py-2.5">
                <span className="w-10 shrink-0 pt-0.5 text-right font-mono text-caption text-neutral-fg3 tabular-nums">
                  {`#${event.seq}`}
                </span>
                <div className="min-w-0 flex-1 text-body text-neutral-fg1">{renderEvent(event)}</div>
                <time
                  dateTime={event.ts}
                  className="shrink-0 pt-0.5 font-mono text-caption text-neutral-fg3 tabular-nums"
                >
                  {formatTime(event.ts, locale)}
                </time>
              </li>
            ))}
          </ol>
        </details>
      ) : null}
    </div>
  );
}

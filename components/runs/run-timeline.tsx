"use client";

import { type ReactNode, useState, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";

import { CircleStop, Hourglass } from "lucide-react";

import { EngineSwitchedEvent } from "@/components/images/timeline/engine-switched";
import { ImageGeneratedEvent } from "@/components/images/timeline/image-generated";
import { ImagePartialEvent } from "@/components/images/timeline/image-partial";
import { useEngineText } from "@/components/images/use-engine-text";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
import {
  ENGINE_LABEL_KEYS,
  type EngineSwitchedData,
  type ImageGeneratedData,
  type ImagePartialData,
} from "@/lib/types/images";

import { runKindKey } from "./run-kind-label";
import { RunStatusBadge } from "./run-status-badge";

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

/** Live run timeline: localized events, seq counter, cancel (US3, US7). */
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
      default:
        return t("detail.progressFallback");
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

  return (
    <div className="flex flex-col gap-4">
      <Card className="p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">
            {t(`kind.${runKindKey(run.kind)}`)}
          </h2>
          <RunStatusBadge state={state} />
        </div>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-caption">
          <dt className="text-neutral-fg3">{t("detail.runId")}</dt>
          <dd className="truncate font-mono text-neutral-fg2">{run.runId}</dd>
        </dl>
        <p
          className="mt-3 text-body text-neutral-fg2"
          role="status"
          aria-live="polite"
        >
          <span className="tabular-nums">
            {t("detail.eventCount", { count: events.length })}
          </span>
          {lastSeq > 0 ? (
            <span className="ml-2 text-neutral-fg3 tabular-nums">
              {t("detail.lastSeq", { seq: lastSeq })}
            </span>
          ) : null}
          {streamLabel ? (
            <span className="ml-2 text-neutral-fg3">{streamLabel}</span>
          ) : null}
        </p>
        {!terminal && typeof lastProgress?.percent === "number" ? (
          <ProgressBar
            className="mt-3"
            value={lastProgress.percent}
            aria-label={t("detail.progressFallback")}
          />
        ) : null}
        {waiting ? (
          <MessageBar
            className="mt-3"
            intent="warning"
            icon={<Hourglass />}
            title={
              waitingEngine(waiting)
                ? tRoot("images.waiting.title")
                : t("detail.waitingQuota")
            }
          >
            {waitingEngine(waiting)
              ? tRoot("images.waiting.engine", {
                  engine: engineLabel(waitingEngine(waiting) ?? ""),
                  position: waiting.position,
                })
              : t("detail.waitingPosition", { position: waiting.position })}
          </MessageBar>
        ) : null}
        {terminalData?.credits ? (
          <p className="mt-3 text-caption text-neutral-fg2">
            {t("detail.creditsSummary", terminalData.credits)}
          </p>
        ) : null}
        {errorCode ? (
          <MessageBar className="mt-3" intent="error">
            {te(errorCode)}
          </MessageBar>
        ) : null}
        {cancelError ? (
          <MessageBar className="mt-3" intent="error">
            {localizeError(te, cancelError)}
          </MessageBar>
        ) : null}
        {canCancel && !terminal ? (
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="mt-4 min-h-11 w-full sm:w-auto"
            disabled={cancelling}
            onClick={onCancel}
          >
            <CircleStop aria-hidden />
            {cancelling ? t("detail.cancelling") : t("detail.cancel")}
          </Button>
        ) : null}
      </Card>

      <section aria-labelledby="run-timeline-heading">
        <h2
          id="run-timeline-heading"
          className="mb-2 text-body font-semibold text-neutral-fg1"
        >
          {t("detail.timeline")}
        </h2>
        {events.length === 0 && !errorCode ? (
          <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
            {t("detail.noEvents")}
          </p>
        ) : (
          <ol className="divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
            {events.map((event) => (
              <li key={event.seq} className="flex items-start gap-3 px-4 py-2.5">
                <span className="w-10 shrink-0 pt-0.5 text-right font-mono text-caption text-neutral-fg3 tabular-nums">
                  {`#${event.seq}`}
                </span>
                <div className="min-w-0 flex-1 text-body text-neutral-fg1">
                  {renderEvent(event)}
                </div>
                <time
                  dateTime={event.ts}
                  className="shrink-0 pt-0.5 font-mono text-caption text-neutral-fg3 tabular-nums"
                >
                  {formatTime(event.ts, locale)}
                </time>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}

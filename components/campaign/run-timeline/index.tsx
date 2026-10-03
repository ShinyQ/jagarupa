"use client";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Check, Minus, TriangleAlert, X } from "lucide-react";

import { type RunEvent, TERMINAL_EVENT_TYPES } from "@/lib/actions/runs/runs.types";
import { formatTime } from "@/lib/i18n/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { AgentStepData, GuardianFindingData, GuardianVerdictData } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import type { RendererContext } from "./renderers";

type Row = { key: string; event: RunEvent };

/**
 * One row per event, except agent steps: the latest status of the same agent,
 * loop and candidate replaces the earlier one in place (started, then
 * completed), so the list reads as steps rather than raw events.
 */
// Event renderers (engine, Guardian, composer and pack cards) load in their own
// chunk; the step markers and times render right away (FR-032 budget).
const TimelineEventBody = dynamic(
  () => import("./renderers").then((m) => m.TimelineEventBody),
  {
    loading: () => (
      <span className="block h-5 w-40 max-w-full rounded-sm skeleton-shimmer" />
    ),
  },
);

export function timelineRows(events: RunEvent[]): Row[] {
  const rows: Row[] = [];
  const stepRow = new Map<string, number>();
  for (const event of events) {
    if (event.type === "agent.step") {
      const data = event.data as unknown as AgentStepData;
      const key = `step:${data.agent}:${data.loop ?? 0}:${data.candidateIndex ?? "all"}`;
      const at = stepRow.get(key);
      if (at !== undefined) {
        rows[at] = { key: rows[at].key, event };
        continue;
      }
      stepRow.set(key, rows.length);
      rows.push({ key: `${key}:${event.seq}`, event });
      continue;
    }
    rows.push({ key: `seq:${event.seq}`, event });
  }
  return rows;
}

type Marker = "done" | "current" | "warn" | "danger" | "muted";

/** Step marker of a row: teal check when done, pulsing clay dot for the live step, muted when skipped or waiting. */
function markerOf(event: RunEvent, last: boolean, live: boolean): Marker {
  const current = last && live;
  switch (event.type) {
    case "agent.step": {
      const status = (event.data as unknown as AgentStepData).status;
      if (status === "completed") return "done";
      if (status === "failed") return "danger";
      if (status === "retrying") return "warn";
      if (status === "skipped") return "muted";
      return live ? "current" : "muted";
    }
    case "guardrail.blocked":
      return event.data.stage === "G3" ? "warn" : "danger";
    case "run.failed":
      return "danger";
    case "run.cancelled":
      return "muted";
    case "guardian.verdict": {
      const verdict = (event.data as unknown as GuardianVerdictData).verdict;
      return verdict === "pass" ? "done" : verdict === "fail" ? "danger" : "warn";
    }
    case "guardian.finding": {
      const severity = (event.data as unknown as GuardianFindingData).severity;
      return severity === "BLOCKER" ? "danger" : severity === "MAJOR" ? "warn" : "muted";
    }
    case "status.waiting_quota":
      return current ? "current" : "muted";
    default:
      return current ? "current" : "done";
  }
}

const MARKER_CLASS: Record<Marker, string> = {
  done: "bg-teal-500 text-white",
  current: "border-2 border-primary bg-card",
  warn: "bg-warning text-warning-foreground",
  danger: "bg-crimson text-white",
  muted: "border-2 border-neutral-stroke1 bg-card text-neutral-fg3",
};

function StepMarker({ marker }: { marker: Marker }) {
  return (
    <span
      aria-hidden
      className={cn(
        "relative z-[1] mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full [&_svg]:size-3 [&_svg]:stroke-[2.5]",
        MARKER_CLASS[marker],
      )}
    >
      {marker === "done" ? <Check /> : null}
      {marker === "current" ? (
        <>
          <span className="absolute -inset-0.5 rounded-full border-2 border-primary opacity-60 animate-ping motion-reduce:hidden" />
          <span className="size-2 rounded-full bg-primary animate-pulse motion-reduce:animate-none" />
        </>
      ) : null}
      {marker === "warn" ? <TriangleAlert /> : null}
      {marker === "danger" ? <X /> : null}
      {marker === "muted" ? <Minus /> : null}
    </span>
  );
}

/**
 * Campaign timeline built from the renderer registry (T057), drawn as vertical
 * steps: teal check when done, clay dot for the live step, muted when skipped.
 */
export function CampaignTimeline({
  events,
  ctx,
  locale,
  headingId,
}: {
  events: RunEvent[];
  ctx: RendererContext;
  locale: AppLocale;
  headingId: string;
}) {
  const t = useTranslations("timeline");
  const rows = timelineRows(events);
  if (rows.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
        {t("empty")}
      </p>
    );
  }
  const live = !events.some((event) => TERMINAL_EVENT_TYPES.includes(event.type));
  return (
    <ol
      aria-labelledby={headingId}
      className="flex flex-col rounded-lg border border-neutral-stroke2 bg-card px-4 py-4"
    >
      {rows.map(({ key, event }, index) => {
        const marker = markerOf(event, index === rows.length - 1, live);
        return (
          <li
            key={key}
            aria-current={marker === "current" ? "step" : undefined}
            className="group relative flex items-start gap-3 pb-4 last:pb-0 animate-in fade-in-0 duration-200 motion-reduce:animate-none"
          >
            <span
              aria-hidden
              className="absolute top-6 bottom-0 left-[9px] w-0.5 rounded-full bg-neutral-stroke2 group-last:hidden"
            />
            <StepMarker marker={marker} />
            <div
              className={cn(
                "min-w-0 flex-1 text-body",
                marker === "current" ? "font-semibold text-neutral-fg1" : "text-neutral-fg1",
              )}
            >
              <TimelineEventBody event={event} ctx={ctx} />
            </div>
            <time
              dateTime={event.ts}
              className="shrink-0 pt-0.5 font-mono text-caption text-neutral-fg3 tabular-nums"
            >
              {formatTime(event.ts, locale)}
            </time>
          </li>
        );
      })}
    </ol>
  );
}

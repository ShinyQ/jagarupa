"use client";

import { useTranslations } from "next-intl";

import type { RunEvent } from "@/lib/actions/runs/runs.types";
import { formatTime } from "@/lib/i18n/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { AgentStepData } from "@/lib/types/campaign";

import { Fallback, type RendererContext, TIMELINE_RENDERERS } from "./renderers";

type Row = { key: string; event: RunEvent };

/**
 * One row per event, except agent steps: the latest status of the same agent,
 * loop and candidate replaces the earlier one in place (started, then
 * completed), so the list reads as steps rather than raw events.
 */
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

/** Campaign timeline built from the renderer registry (T057). */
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
  return (
    <ol
      aria-labelledby={headingId}
      className="divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
    >
      {rows.map(({ key, event }) => {
        const Render = TIMELINE_RENDERERS[event.type] ?? Fallback;
        return (
          <li
            key={key}
            className="flex items-start gap-3 px-4 py-2.5 animate-in fade-in-0 duration-200 motion-reduce:animate-none"
          >
            <div className="min-w-0 flex-1 text-body text-neutral-fg1">
              <Render event={event} ctx={ctx} />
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

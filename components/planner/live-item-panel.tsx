"use client";

import { useId, useMemo } from "react";

import Link from "next/link";

import { CampaignTimeline } from "@/components/campaign/run-timeline";
import { ConnectionStatus } from "@/components/campaign/run-timeline/connection-status";
import type { RendererContext } from "@/components/campaign/run-timeline/renderers";
import type { RunEvent } from "@/lib/actions/runs/runs.types";
import { useRunEvents } from "@/lib/hooks/use-run-events";
import { studioRunHref } from "@/lib/nav/seller-menu";
import type { PlanItem } from "@/lib/types/planner";

import { ItemStateChip } from "./state-chip";
import { usePlannerText } from "./use-planner-text";

const COMPACT_ROWS = 6;
const NO_EVENTS: RunEvent[] = [];

function LiveTimeline({ runId, planId }: { runId: string; planId: string }) {
  const { t, locale } = usePlannerText();
  const headingId = useId();
  const stream = useRunEvents(runId);
  const expired = stream.errorCode === "RUN_HISTORY_EXPIRED";
  const events = expired ? NO_EVENTS : stream.events;
  const recent = useMemo(() => events.slice(-COMPACT_ROWS), [events]);
  const ctx: RendererContext = {
    runId,
    shownGenerations: new Set(),
    candidateNumber: () => 1,
    presetOf: () => null,
  };
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <h3 id={headingId} className="text-body font-semibold text-neutral-fg1">
          {t("live.steps")}
        </h3>
        {!expired ? <ConnectionStatus status={stream.status} className="ml-auto" /> : null}
      </div>
      {expired ? (
        <p className="rounded-lg border border-neutral-stroke2 bg-card p-3 text-body text-neutral-fg2">
          {t("live.expired")}
        </p>
      ) : (
        <CampaignTimeline events={recent} ctx={ctx} locale={locale} headingId={headingId} />
      )}
      <Link
        href={`${studioRunHref(runId)}?planId=${encodeURIComponent(planId)}`}
        className="inline-flex min-h-11 items-center self-start rounded-sm text-body text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
      >
        {t("live.openRun")}
      </Link>
    </div>
  );
}

/**
 * Live panel of the item being made (T049): the 006 timeline in compact form
 * (last steps only) through `use-run-events`; the plan page refreshes every 15 s.
 */
export function LiveItemPanel({
  planId,
  items,
  products,
  customNames,
}: {
  planId: string;
  items: PlanItem[];
  products: Record<string, string>;
  customNames?: Record<string, string>;
}) {
  const { t, itemMomentName } = usePlannerText();
  const running =
    items.find((item) => item.state === "running" && item.latestRunId) ??
    items.find((item) => item.state === "queued" && item.latestRunId) ??
    null;
  return (
    <section
      aria-labelledby="live-item"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-col gap-0.5">
        <h2 id="live-item" className="text-subtitle font-semibold text-neutral-fg1">
          {t("live.title")}
        </h2>
        <p className="text-caption text-neutral-fg3">{t("live.refreshing")}</p>
      </div>
      {running && running.latestRunId ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <p className="min-w-0 flex-1 truncate text-body text-neutral-fg1">
              {products[running.productSkuClusterId] ?? t("item.unknownProduct")}
              {" \u00b7 "}
              {itemMomentName(running.occurrenceId, customNames)}
            </p>
            <ItemStateChip state={running.state} />
          </div>
          <LiveTimeline key={running.latestRunId} runId={running.latestRunId} planId={planId} />
        </>
      ) : (
        <p className="text-body text-neutral-fg2">{t("live.empty")}</p>
      )}
    </section>
  );
}

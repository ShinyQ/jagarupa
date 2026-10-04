import { getTranslations } from "next-intl/server";

import { AlertTriangle, CircleCheck, Loader } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { EvalOverview } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

import { defaultDataset } from "./readiness";

/**
 * One-line eval readiness shown while no eval summary exists: replaces the
 * empty metric tiles with what blocks the first eval, from the overview data
 * (golden set version, brief counts, photo readiness, a running eval).
 */
export async function EvalReadinessStrip({
  overview,
  className,
}: {
  overview: EvalOverview;
  className?: string;
}) {
  const t = await getTranslations("eval.readiness");
  const dataset = defaultDataset(overview.datasets);
  const state = overview.activeEvalRunId
    ? "running"
    : !dataset
      ? "noDataset"
      : dataset.runnable
        ? "ready"
        : "notReady";
  const Icon =
    state === "ready" ? CircleCheck : state === "running" ? Loader : AlertTriangle;
  const detail =
    state === "running"
      ? t("running", { id: overview.activeEvalRunId ?? "" })
      : state === "noDataset"
        ? t("noDataset")
        : state === "ready"
          ? t("ready", {
              version: dataset?.datasetVersion ?? "",
              briefs: dataset?.briefs ?? 0,
              mustRefuse: dataset?.mustRefuse ?? 0,
            })
          : t("notReady", {
              version: dataset?.datasetVersion ?? "",
              briefs: dataset?.briefs ?? 0,
            });

  return (
    <section
      aria-labelledby="eval-readiness-title"
      className={cn(
        "flex items-start gap-3 rounded-lg border border-neutral-stroke2 bg-card px-4 py-3",
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md",
          state === "ready"
            ? "bg-status-success-bg text-status-success-fg"
            : state === "running"
              ? "bg-neutral-bg3 text-neutral-fg2"
              : "bg-status-warning-bg text-status-warning-fg",
        )}
      >
        <Icon strokeWidth={ICON_STROKE} className="size-4" />
      </span>
      <div className="min-w-0 flex-1">
        <h2 id="eval-readiness-title" className="text-subtitle text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="mt-0.5 text-dense text-neutral-fg2">{detail}</p>
        {dataset && !dataset.released ? (
          <p className="mt-0.5 text-caption text-neutral-fg3">
            {t("notReleased", { version: dataset.datasetVersion })}
          </p>
        ) : null}
      </div>
    </section>
  );
}

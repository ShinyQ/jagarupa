import { useTranslations } from "next-intl";

import { MessageBar } from "@/components/ui/message-bar";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatIdr, formatPercent, formatUsd } from "@/lib/health/format";
import type { BudgetStatus } from "@/lib/types/health";
import { cn } from "@/lib/utils";

const MARKERS = [0.5, 0.8, 1] as const;

/**
 * Month-to-date platform cost against the monthly budget with a linear
 * month-end forecast and markers at 50, 80 and 100% (FR-046). Warning from 80%.
 */
export function BudgetCard({ budget }: { budget: BudgetStatus }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("ops.budget");
  const ratio = budget.monthlyUsd > 0 ? budget.mtdUsd / budget.monthlyUsd : 0;
  const forecastRatio =
    budget.monthlyUsd > 0 ? budget.forecastUsd / budget.monthlyUsd : 0;
  const warn =
    budget.thresholdState === "warn80" || budget.thresholdState === "over100";
  const over = budget.thresholdState === "over100";
  // Scale so the 100% marker and a forecast above budget both fit.
  const scale = Math.max(1.1, forecastRatio, ratio);
  const pos = (value: number) => `${Math.min(100, (value / scale) * 100)}%`;

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-[14px] leading-5 font-semibold text-neutral-fg2">
          {t("title", { name: budget.name })}
        </h3>
        <span className="metric text-caption text-neutral-fg3">
          {t("monthly", { usd: formatUsd(budget.monthlyUsd, locale) })}
        </span>
      </div>
      <p className="flex flex-wrap items-baseline gap-x-2">
        <span
          className={cn(
            "font-display text-title1 metric",
            over ? "text-status-danger-fg" : "text-neutral-fg1",
          )}
        >
          {formatUsd(budget.mtdUsd, locale)}
        </span>
        <span className="metric text-[14px] leading-5 text-neutral-fg3">
          {formatIdr(budget.mtdIdr)}
        </span>
      </p>
      <div
        role="img"
        aria-label={t("barLabel", {
          pct: formatPercent(ratio, locale),
          forecast: formatPercent(forecastRatio, locale),
        })}
        className="relative h-3 w-full rounded-full bg-neutral-bg3"
      >
        <div
          className={cn(
            "absolute inset-y-0 left-0 rounded-full",
            over
              ? "bg-crimson"
              : warn
                ? "bg-status-warning-strong"
                : "bg-teal-500",
          )}
          style={{ width: pos(ratio) }}
        />
        <div
          aria-hidden
          className="absolute inset-y-[-3px] w-0.5 bg-neutral-fg2"
          style={{ left: pos(forecastRatio) }}
        />
        {MARKERS.map((marker) => (
          <div
            key={marker}
            aria-hidden
            className="absolute inset-y-0 w-px bg-neutral-bg1"
            style={{ left: pos(marker) }}
          />
        ))}
      </div>
      <div className="relative h-4 text-caption text-neutral-fg3" aria-hidden>
        {MARKERS.map((marker) => (
          <span
            key={marker}
            className="absolute -translate-x-1/2 metric"
            style={{ left: pos(marker) }}
          >
            {formatPercent(marker, locale)}
          </span>
        ))}
      </div>
      <p className="metric text-[14px] leading-5 text-neutral-fg2">
        {t("forecast", {
          usd: formatUsd(budget.forecastUsd, locale),
          pct: formatPercent(forecastRatio, locale),
        })}
      </p>
      {warn ? (
        <MessageBar intent={over ? "error" : "warning"}>
          {over ? t("over") : t("warn80")}
        </MessageBar>
      ) : null}
      <p className="text-caption text-neutral-fg3">{t("fromLedger")}</p>
    </div>
  );
}

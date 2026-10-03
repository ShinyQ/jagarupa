"use client";

import { useState, useTransition } from "react";

import { Layers, RotateCcw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getSeriesCheck } from "@/lib/actions/planner/get-series-check";
import { formatCount } from "@/lib/planner/format";
import type { Plan, PlanItem, SeriesCheck } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

function metric(value: number | null | undefined, digits = 0): string | null {
  return value === null || value === undefined ? null : value.toFixed(digits);
}

/**
 * "Keseragaman seri" (US4, FR-034 to FR-036): score against the target,
 * metric breakdown and "Terlalu mirip" pairs with "Buat ulang". Advice only.
 */
export function SeriesCheckCard({
  plan,
  products,
  onChecked,
  onRetry,
}: {
  plan: Plan;
  products: Record<string, string>;
  onChecked: () => void;
  onRetry?: (item: PlanItem) => void;
}) {
  const { t, locale, error: errorText } = usePlannerText();
  const [result, setResult] = useState<SeriesCheck | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const items = new Map(plan.items.map((item) => [item.itemId, item]));
  const nameOf = (itemId: string) => {
    const item = items.get(itemId);
    return item ? (products[item.productSkuClusterId] ?? t("item.unknownProduct")) : itemId;
  };

  function run() {
    setError(null);
    startTransition(async () => {
      const check = await getSeriesCheck(plan.planId);
      if (!check.ok) {
        setError(check.error);
        return;
      }
      setResult(check.data);
      // The check may store its result on the plan and change the etag.
      onChecked();
    });
  }

  const status = result?.status ?? (plan.seriesCheckStatus === "stale" ? null : plan.seriesCheckStatus) ?? null;
  const rows: { key: string; label: string; value: string | null }[] = result
    ? [
        { key: "preset", label: t("series.metric.presetMatch"), value: metric(result.metrics.presetMatch != null ? result.metrics.presetMatch * 100 : null) },
        { key: "palette", label: t("series.metric.palette"), value: metric(result.metrics.paletteSpreadDeltaE, 1) },
        { key: "brightness", label: t("series.metric.brightness"), value: metric(result.metrics.brightnessSpread, 1) },
        { key: "contrast", label: t("series.metric.contrast"), value: metric(result.metrics.contrastSpread, 1) },
      ]
    : [];

  return (
    <section aria-labelledby="series-check" className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4">
      <div className="flex flex-wrap items-start gap-2">
        <Layers aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-5 shrink-0 text-brand-foreground" />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="series-check" className="text-subtitle font-semibold text-neutral-fg1">
            {t("series.title")}
          </h2>
          <p className="text-caption text-neutral-fg3">{t("series.advice")}</p>
        </div>
        {status ? (
          <Badge
            appearance="tint"
            size="lg"
            color={status === "seragam" ? "success" : status === "kurang_seragam" ? "warning" : "neutral"}
          >
            {t(`series.status.${status}`)}
          </Badge>
        ) : null}
      </div>

      {plan.seriesCheckStatus === "stale" && !result ? (
        <p className="text-caption text-neutral-fg2">{t("series.stale")}</p>
      ) : null}

      {result ? (
        <div className="flex flex-col gap-3" role="status" aria-live="polite">
          {result.status === "not_enough_items" ? (
            <p className="text-body text-neutral-fg2">{t("series.notEnough", { min: 2 })}</p>
          ) : (
            <>
              <p className="flex flex-wrap items-baseline gap-x-3">
                <span className="text-title3 font-semibold text-neutral-fg1 tabular-nums">
                  {t("series.score", { score: formatCount(Math.round(result.score ?? 0), locale) })}
                </span>
                <span className="text-caption text-neutral-fg3">
                  {t("series.target", { target: result.target })}
                  {" \u00b7 "}
                  {t("series.itemsIncluded", { count: result.itemsIncluded })}
                </span>
              </p>
              <p className="text-body text-neutral-fg1">
                {result.status === "seragam" ? t("series.adviceSeragam") : t("series.adviceKurang")}
              </p>
              <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 text-caption">
                {rows.map((row) => (
                  <div key={row.key} className="contents">
                    <dt className="text-neutral-fg3">{row.label}</dt>
                    <dd className="font-mono text-neutral-fg1 tabular-nums">{row.value ?? t("series.noValue")}</dd>
                  </div>
                ))}
              </dl>
              {!result.metrics.embeddingAvailable ? (
                <p className="text-caption text-neutral-fg3">{t("series.noEmbedding")}</p>
              ) : null}
            </>
          )}
          {result.nearDuplicates.length > 0 ? (
            <div className="flex flex-col gap-2">
              <h3 className="text-body font-semibold text-neutral-fg1">{t("series.tooSimilar")}</h3>
              <ul className="flex flex-col gap-2">
                {result.nearDuplicates.map((pair) => {
                  const target = items.get(pair.itemB);
                  return (
                    <li
                      key={`${pair.itemA}:${pair.itemB}`}
                      className="flex flex-wrap items-center gap-2 rounded-md border border-status-warning-border bg-status-warning-bg px-3 py-2"
                    >
                      <span className="min-w-0 flex-1 text-body text-neutral-fg1">
                        {t("series.pair", { a: nameOf(pair.itemA), b: nameOf(pair.itemB) })}
                      </span>
                      {target && onRetry ? (
                        <Button type="button" variant="outline" className="min-h-11" onClick={() => onRetry(target)}>
                          <RotateCcw aria-hidden />
                          {t("item.retry")}
                        </Button>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}

      {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
      <Button type="button" variant="outline" className="min-h-11 self-start" onClick={run} disabled={pending}>
        {pending ? t("series.checking") : t("series.check")}
      </Button>
    </section>
  );
}

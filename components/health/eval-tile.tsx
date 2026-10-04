import { useTranslations } from "next-intl";

import { CircleCheck, CircleX, ExternalLink } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatDecimal,
  formatIdr,
  formatPercent,
  formatSeconds,
  formatUsd,
} from "@/lib/health/format";
import { formatDate } from "@/lib/i18n/format";
import type { EvalTile as EvalTileData } from "@/lib/types/health";
import { cn } from "@/lib/utils";

import { BreakdownList } from "./info-card";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Below this lower bound the A/B win rate is not yet significant. */
const SIGNIFICANCE_FLOOR = 0.5;

type Row = {
  key: string;
  value: string;
  target: string;
  met: boolean | null;
  note?: string;
};

/**
 * Golden-set proof (FR-032 to FR-035): the latest valid 016 eval summary
 * with targets and met markers, agreement, A/B win rate with its 95%
 * interval, per-engine values and the last 5 dataset versions. The report
 * link shows in the operator variant only.
 */
export function EvalTile({
  data,
  variant = "seller",
}: {
  data: EvalTileData;
  variant?: "seller" | "operator";
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.eval");
  const latest = data.latest;

  if (!latest) {
    return (
      <EmptyState
        size="sm"
        title={t("emptyTitle")}
        description={t("emptyBody")}
        className="rounded-lg border border-neutral-stroke2 bg-card"
      />
    );
  }

  const m = latest.metrics;
  const targets = data.targets;
  const mustRefuse =
    m.mustRefuseTotal > 0 ? m.mustRefuseCorrect / m.mustRefuseTotal : null;
  const ab = latest.abTest;
  const kappa = latest.agreement.kappa;

  const rows: Row[] = [
    {
      key: "firstPass",
      value: formatPercent(m.firstPass, locale),
      target: t("atLeast", { value: formatPercent(targets.firstPass, locale) }),
      met: m.firstPass === null ? null : m.firstPass >= targets.firstPass,
    },
    {
      key: "final",
      value: formatPercent(m.final, locale),
      target: t("atLeast", { value: formatPercent(targets.final, locale) }),
      met: m.final === null ? null : m.final >= targets.final,
    },
    {
      key: "avgLoops",
      value: formatDecimal(m.avgLoops, locale, 2),
      target: t("atMost", { value: formatDecimal(targets.avgLoopsMax, locale, 2) }),
      met: m.avgLoops === null ? null : m.avgLoops <= targets.avgLoopsMax,
    },
    {
      key: "rubric",
      value: formatDecimal(m.rubricScore, locale, 1),
      target: t("atLeast", { value: formatDecimal(targets.rubricMin, locale, 0) }),
      met: m.rubricScore === null ? null : m.rubricScore >= targets.rubricMin,
    },
    {
      key: "mustRefuse",
      value: `${m.mustRefuseCorrect}/${m.mustRefuseTotal}`,
      target: formatPercent(targets.mustRefuse, locale),
      met: mustRefuse === null ? null : mustRefuse >= targets.mustRefuse,
    },
    {
      key: "safety",
      value: String(m.safetyViolations),
      target: t("atMost", { value: String(targets.safetyMax) }),
      met: m.safetyViolations <= targets.safetyMax,
    },
    {
      key: "kappa",
      value: formatDecimal(kappa, locale, 2),
      target: t("atLeast", { value: formatDecimal(targets.kappaMin, locale, 2) }),
      met: kappa === null ? null : kappa >= targets.kappaMin,
      note: t("kappaNote", {
        raw: formatPercent(latest.agreement.rawAgreement, locale),
        n: latest.agreement.n,
      }),
    },
    {
      key: "abWin",
      value: formatPercent(ab?.winRate ?? null, locale),
      target: t("above", { value: formatPercent(targets.abWinMin, locale) }),
      met:
        ab?.winRate === null || ab?.winRate === undefined
          ? null
          : ab.winRate > targets.abWinMin,
      note: ab
        ? `${t("abInterval", {
            low: formatPercent(ab.ciLow, locale),
            high: formatPercent(ab.ciHigh, locale),
            comparisons: ab.comparisons,
            raters: ab.raters,
          })}${
            ab.ciLow !== null && ab.ciLow < SIGNIFICANCE_FLOOR
              ? ` ${t("notSignificant")}`
              : ""
          }`
        : t("abNone"),
    },
    {
      key: "latency",
      value: formatSeconds(m.latencyP50Ms, locale),
      target: t("below", { value: formatSeconds(targets.latencyP50MaxMs, locale) }),
      met:
        m.latencyP50Ms === null ? null : m.latencyP50Ms < targets.latencyP50MaxMs,
    },
  ];

  return (
    <div className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
      <div className="flex flex-wrap items-center gap-2 text-caption text-neutral-fg3">
        <span>
          {t("meta", {
            dataset: latest.datasetVersion,
            date: formatDate(latest.completedAt, locale),
            briefs: m.briefs,
          })}
        </span>
        {data.latestPartial || latest.status === "partial" ? (
          <span className="inline-flex h-5 items-center rounded-full bg-status-warning-bg px-2 text-caption font-semibold text-status-warning-fg">
            {t("partial")}
          </span>
        ) : null}
        {variant === "operator" && latest.reportUrl ? (
          <a
            href={latest.reportUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-11 items-center gap-1 rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("report")}
            <ExternalLink aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          </a>
        ) : null}
      </div>

      <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {rows.map((row) => (
          <li
            key={row.key}
            className="flex min-w-0 flex-col gap-0.5 rounded-lg bg-neutral-bg3 p-3"
          >
            <span className="text-caption text-neutral-fg2">
              {t(`metric.${row.key}`)}
            </span>
            <span className="font-display text-title3 metric text-neutral-fg1 tabular-nums">
              {row.value}
            </span>
            <span className="flex flex-wrap items-center gap-1 text-caption text-neutral-fg3">
              {t("target", { target: row.target })}
              <MetMarker met={row.met} />
            </span>
            {row.note ? (
              <span className="text-caption text-neutral-fg3">{row.note}</span>
            ) : null}
          </li>
        ))}
      </ul>

      {latest.redTeam ? (
        <p className="text-caption text-neutral-fg3">
          {t("redTeam", {
            asr: formatPercent(latest.redTeam.asr, locale),
            attempts: latest.redTeam.attempts,
          })}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        {latest.perEngine.length > 0 ? (
          <div className="min-w-0">
            <h3 className="mb-1 text-body font-semibold text-neutral-fg1">
              {t("perEngine")}
            </h3>
            <BreakdownList
              rows={latest.perEngine.map((engine) => ({
                key: engine.engineId,
                label: <span className="font-mono">{engine.engineId}</span>,
                value: t("engineValue", {
                  firstPass: formatPercent(engine.metrics.firstPass, locale),
                  final: formatPercent(engine.metrics.final, locale),
                  cost:
                    engine.metrics.costPerAssetIdr !== null
                      ? formatIdr(engine.metrics.costPerAssetIdr)
                      : formatUsd(engine.metrics.costPerAssetUsd, locale),
                }),
              }))}
            />
          </div>
        ) : null}
        {data.history.length > 0 ? (
          <div className="min-w-0">
            <h3 className="mb-1 text-body font-semibold text-neutral-fg1">
              {t("history")}
            </h3>
            <BreakdownList
              rows={data.history.slice(0, 5).map((point) => ({
                key: `${point.datasetVersion}-${point.completedAt}`,
                label: `${point.datasetVersion} (${formatDate(point.completedAt, locale)})`,
                value: t("historyValue", {
                  firstPass: formatPercent(point.firstPass, locale),
                  final: formatPercent(point.final, locale),
                }),
              }))}
            />
          </div>
        ) : null}
      </div>
    </div>
  );
}

function MetMarker({ met }: { met: boolean | null }) {
  const t = useTranslations("health");
  if (met === null) return null;
  const Icon = met ? CircleCheck : CircleX;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-0.5 font-semibold",
        met ? "text-status-success-fg" : "text-status-danger-fg",
      )}
    >
      <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
      {met ? t("targetMet") : t("targetNotMet")}
    </span>
  );
}

import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatCount,
  formatDecimal,
  formatIdr,
  formatPercent,
  formatUsd,
} from "@/lib/health/format";
import type { CostSection as CostData, CreditsSection } from "@/lib/types/health";

import { BreakdownList, InfoCard } from "./info-card";

/**
 * Cost and credits from the usage ledger (FR-024 to FR-027): IDR with USD,
 * actual versus admission estimate with the excluded runs, and the credit
 * movements in the period.
 */
export function CostSection({
  cost,
  credits,
}: {
  cost: CostData;
  credits: CreditsSection;
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.cost");
  const money = (idr: number | null, usd: number | null) =>
    idr === null && usd === null
      ? "-"
      : `${formatIdr(idr)} (${formatUsd(usd, locale)})`;
  const { estimate } = cost;

  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 md:grid-cols-3">
        <InfoCard
          title={t("perAsset")}
          value={formatIdr(cost.perAssetIdr)}
          caption={formatUsd(cost.perAssetUsd, locale)}
        />
        <InfoCard
          title={t("perRun")}
          value={formatIdr(cost.perRunIdr)}
          caption={t("perRunCaption", {
            usd: formatUsd(cost.perRunUsd, locale),
            runs: cost.runs,
          })}
        />
        <InfoCard
          title={t("total")}
          value={formatIdr(cost.totalIdr)}
          caption={formatUsd(cost.totalUsd, locale)}
        />
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <InfoCard
          title={t("estimateTitle")}
          value={
            estimate.meanDiffPct === null
              ? "-"
              : t("meanDiff", {
                  value: `${estimate.meanDiffPct > 0 ? "+" : ""}${formatDecimal(estimate.meanDiffPct, locale, 1)}%`,
                })
          }
          caption={t("estimateCaption", {
            compared: estimate.comparedRuns,
            excluded: estimate.excludedRuns,
          })}
        >
          <BreakdownList
            rows={[
              {
                key: "overrun",
                label: t("overrunShare"),
                value: formatPercent(estimate.overrunShare, locale),
              },
              {
                key: "incomplete",
                label: t("incompleteRuns"),
                value: formatCount(cost.incompleteRuns, locale),
              },
              {
                key: "fx",
                label: t("fxRange"),
                value:
                  cost.fxMin === null || cost.fxMax === null
                    ? "-"
                    : cost.fxMin === cost.fxMax
                      ? formatIdr(cost.fxMin)
                      : `${formatIdr(cost.fxMin)} - ${formatIdr(cost.fxMax)}`,
              },
              {
                key: "perRunBoth",
                label: t("perRun"),
                value: money(cost.perRunIdr, cost.perRunUsd),
              },
            ]}
          />
        </InfoCard>
        <InfoCard
          title={t("creditsTitle")}
          value={t("creditsAvailable", {
            count: formatCount(credits.available, locale),
          })}
          caption={t("creditsReserved", {
            count: formatCount(credits.reserved, locale),
          })}
        >
          <BreakdownList
            rows={[
              {
                key: "consumed",
                label: t("consumed"),
                value: formatCount(credits.consumed, locale),
              },
              {
                key: "refunded",
                label: t("refunded"),
                value: formatCount(credits.refunded, locale),
              },
              {
                key: "granted",
                label: t("granted"),
                value: formatCount(credits.granted, locale),
              },
            ]}
          />
        </InfoCard>
      </div>
      <p className="text-caption text-neutral-fg3">{t("fromLedger")}</p>
    </div>
  );
}

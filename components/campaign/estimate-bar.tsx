"use client";

import { useTranslations } from "next-intl";

import { useEngineText } from "@/components/images/use-engine-text";
import { formatRupiah } from "@/lib/i18n/format";
import type { CampaignEstimate } from "@/lib/types/campaign";
import type { CostEstimate } from "@/lib/types/images";

/**
 * Pre-start estimate (FR-006, FR-038): IDR and credits for the selected
 * engine, candidate count N with its reason, loop cap. Shown inline on the
 * Style step (017); Start lives in the wizard action bar and stays disabled
 * while no estimate is available.
 */
export function EstimateBar({
  estimate,
  selected,
  loading,
  incomplete,
}: {
  estimate: CampaignEstimate | null;
  selected: CostEstimate | null;
  loading: boolean;
  incomplete: boolean;
}) {
  const t = useTranslations("studio");
  const { creditsText } = useEngineText();
  const ready =
    !loading && !incomplete && estimate !== null && selected !== null;

  let status: string;
  if (incomplete) status = t("estimate.incomplete");
  else if (loading) status = t("estimate.loading");
  else if (!ready) status = t("estimate.unavailable");
  else status = "";

  return (
    <div className="rounded-lg border border-neutral-stroke2 bg-card p-4">
      <div role="status" aria-live="polite">
        <p className="text-caption text-neutral-fg3">{t("estimate.title")}</p>
        {ready ? (
          <>
            <p className="flex flex-wrap items-baseline gap-x-2">
              <span className="font-display text-title3 text-neutral-fg1 tabular-nums">
                {formatRupiah(selected.idr)}
              </span>
              <span className="text-body text-neutral-fg2 tabular-nums">
                {creditsText(selected.credits)}
              </span>
            </p>
            <p className="text-caption text-neutral-fg2">
              {estimate.skipsGeneration
                ? t("estimate.skipsGeneration")
                : `${t("estimate.candidates", { n: estimate.n })} \u00b7 ${t("estimate.loopCap", { cap: estimate.loopCap })}`}
            </p>
            {!estimate.skipsGeneration && estimate.nReason !== "default" ? (
              <p className="text-caption font-semibold text-status-warning-fg">
                {t(`estimate.nReason.${estimate.nReason}`, { n: estimate.n })}
              </p>
            ) : null}
          </>
        ) : (
          <p className="text-body text-neutral-fg2">{status}</p>
        )}
      </div>
      <p className="mt-2 text-caption text-neutral-fg3">{t("startHint")}</p>
    </div>
  );
}

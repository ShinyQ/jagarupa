"use client";

import { useTranslations } from "next-intl";

import { Loader2, Play } from "lucide-react";

import { useEngineText } from "@/components/images/use-engine-text";
import { Button } from "@/components/ui/button";
import { formatRupiah } from "@/lib/i18n/format";
import type { CampaignEstimate } from "@/lib/types/campaign";
import type { CostEstimate } from "@/lib/types/images";

/**
 * Pre-start estimate (FR-006, FR-038): IDR and credits for the selected
 * engine, candidate count N with its reason, loop cap. Start stays disabled
 * while no estimate is available.
 */
export function EstimateBar({
  estimate,
  selected,
  loading,
  incomplete,
  canStart,
  starting,
  onStart,
}: {
  estimate: CampaignEstimate | null;
  selected: CostEstimate | null;
  loading: boolean;
  incomplete: boolean;
  canStart: boolean;
  starting: boolean;
  onStart: () => void;
}) {
  const t = useTranslations("studio");
  const { creditsText } = useEngineText();
  const ready = !loading && !incomplete && estimate !== null && selected !== null;

  let status: string;
  if (incomplete) status = t("estimate.incomplete");
  else if (loading) status = t("estimate.loading");
  else if (!ready) status = t("estimate.unavailable");
  else status = "";

  return (
    <div className="sticky bottom-16 z-20 -mx-4 border-t border-neutral-stroke2 bg-card px-4 py-3 sm:-mx-6 sm:px-6 md:bottom-0 md:mx-0 md:rounded-lg md:border">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="min-w-0 flex-1" role="status" aria-live="polite">
          <p className="text-caption text-neutral-fg3">{t("estimate.title")}</p>
          {ready ? (
            <>
              <p className="flex flex-wrap items-baseline gap-x-2">
                <span className="text-subtitle font-semibold text-neutral-fg1 tabular-nums">
                  {formatRupiah(selected.idr)}
                </span>
                <span className="text-caption text-neutral-fg2 tabular-nums">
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
        <Button
          type="button"
          size="lg"
          className="min-h-11 w-full sm:w-auto sm:min-w-40"
          disabled={!ready || !canStart || starting}
          onClick={onStart}
        >
          {starting ? (
            <Loader2 aria-hidden className="animate-spin motion-reduce:animate-none" />
          ) : (
            <Play aria-hidden />
          )}
          {starting ? t("starting") : t("start")}
        </Button>
      </div>
    </div>
  );
}

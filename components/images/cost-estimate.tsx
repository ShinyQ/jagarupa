"use client";

import { badgeVariants } from "@/components/ui/badge";
import { formatRupiah } from "@/lib/i18n/format";
import type { CostEstimate as Estimate } from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { useEngineText } from "./use-engine-text";

/** Rupiah plus credits with an "perkiraan" label for unmeasured engines (FR-014). */
export function CostEstimate({
  estimate,
  loading = false,
  id,
  className,
}: {
  estimate: Pick<Estimate, "credits" | "idr" | "approximate"> | null;
  loading?: boolean;
  id?: string;
  className?: string;
}) {
  const { t, creditsText } = useEngineText();

  if (loading) {
    return (
      <span id={id} className={cn("flex flex-col gap-1", className)} role="status">
        <span className="sr-only">{t("images.estimate.loading")}</span>
        <span aria-hidden className="skeleton-shimmer block h-5 w-24 rounded-sm" />
        <span aria-hidden className="skeleton-shimmer block h-4 w-16 rounded-sm" />
      </span>
    );
  }

  if (!estimate) {
    return (
      <span id={id} className={cn("text-caption text-neutral-fg3", className)}>
        {t("images.estimate.unavailable")}
      </span>
    );
  }

  return (
    <span id={id} className={cn("flex flex-col gap-0.5", className)}>
      <span className="sr-only">{t("images.estimate.label")}</span>
      <span className="flex flex-wrap items-center gap-1.5">
        <span className="text-subtitle font-semibold text-neutral-fg1 tabular-nums">
          {formatRupiah(estimate.idr)}
        </span>
        {estimate.approximate ? (
          <span
            title={t("images.estimate.approximateHint")}
            className={badgeVariants({ appearance: "outline", color: "neutral", size: "sm" })}
          >
            {t("images.estimate.approximate")}
          </span>
        ) : null}
      </span>
      <span className="text-caption text-neutral-fg3 tabular-nums">
        {creditsText(estimate.credits)}
      </span>
    </span>
  );
}

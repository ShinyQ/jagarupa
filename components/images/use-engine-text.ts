"use client";

import { useTranslations } from "next-intl";

import { formatRupiah } from "@/lib/i18n/format";
import {
  type CostEstimate,
  ENGINE_LABEL_KEYS,
  type EngineCapabilityBadge,
} from "@/lib/types/images";

/** Localized engine labels, badge lists and estimate text shared by the image components. */
export function useEngineText() {
  const t = useTranslations();

  function engineLabel(idOrKey: string, labelKey?: string): string {
    const key = labelKey ?? ENGINE_LABEL_KEYS[idOrKey];
    return key && t.has(key) ? t(key) : idOrKey;
  }

  function badgeLabel(badge: EngineCapabilityBadge | "approximate"): string {
    const key = `images.badge.${badge}`;
    return t.has(key) ? t(key) : badge;
  }

  function creditsText(count: number): string {
    return t("images.estimate.credits", { count });
  }

  function estimateText(
    estimate: Pick<CostEstimate, "credits" | "idr" | "approximate">,
  ): string {
    const text = t("images.estimate.summary", {
      idr: formatRupiah(estimate.idr),
      credits: creditsText(estimate.credits),
    });
    return estimate.approximate
      ? `${text} (${t("images.estimate.approximate")})`
      : text;
  }

  return { t, engineLabel, badgeLabel, creditsText, estimateText };
}

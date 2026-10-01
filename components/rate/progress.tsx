"use client";

import { useTranslations } from "next-intl";

import { ProgressBar } from "@/components/ui/progress-bar";

/** "Pasangan x dari y" with a thin bar. */
export function RateProgress({ rated, total }: { rated: number; total: number }) {
  const t = useTranslations("rate.progress");
  const current = Math.min(total, rated + 1);
  const label = t("label", { current, total });
  return (
    <div className="flex flex-col gap-1.5">
      <p className="metric text-caption text-neutral-fg2" aria-live="polite">
        {label}
      </p>
      <ProgressBar value={rated} max={Math.max(1, total)} aria-label={label} />
    </div>
  );
}

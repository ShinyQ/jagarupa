"use client";

import { formatRupiah } from "@/lib/i18n/format";
import type { EngineSwitchedData } from "@/lib/types/images";

import { useEngineText } from "../use-engine-text";

/** `image.engine_switched`: plain notice with from, to, reason and the new estimate (FR-041). */
export function EngineSwitchedEvent({ data }: { data: EngineSwitchedData }) {
  const { t, engineLabel, creditsText } = useEngineText();
  const reasonKey = `images.fallback.reason.${data.reason}`;
  const estimate = t("images.fallback.newEstimate", {
    idr: formatRupiah(data.estimate.idr),
    credits: creditsText(data.estimate.credits),
  });
  return (
    <div className="flex flex-col gap-0.5">
      <span>
        {t("images.fallback.switched", {
          from: engineLabel(data.from),
          to: engineLabel(data.to),
          reason: t.has(reasonKey)
            ? t(reasonKey)
            : t("images.fallback.reason.unavailable"),
        })}
      </span>
      <span className="text-caption text-neutral-fg3">
        {data.estimate.approximate
          ? `${estimate} (${t("images.estimate.approximate")})`
          : estimate}
      </span>
    </div>
  );
}

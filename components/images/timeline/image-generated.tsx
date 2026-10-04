"use client";

import { TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { formatRupiah } from "@/lib/i18n/format";
import type { ImageGeneratedData } from "@/lib/types/images";

import { GenerationThumb } from "../generation-thumb";
import { useEngineText } from "../use-engine-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** `image.generated`: stored image with its engine, cost and "perlu ditinjau" flag (FR-045). */
export function ImageGeneratedEvent({ data }: { data: ImageGeneratedData }) {
  const { t, engineLabel } = useEngineText();
  const engine = engineLabel(data.engineId);
  const stageKey = `images.generated.stage.${data.stage}`;
  const stage = t.has(stageKey) ? t(stageKey) : data.stage;
  const needsReview = data.safetyAction === "needs_review";
  return (
    <div className="flex flex-col gap-2">
      <span>{t("images.generated.event", { stage, engine })}</span>
      <div className="flex flex-wrap items-center gap-1.5">
        {needsReview ? (
          <Badge appearance="tint" color="warning" size="lg" className="gap-1">
            <TriangleAlert
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-3.5"
            />
            {t("images.safety.needs_review")}
          </Badge>
        ) : null}
        {typeof data.costIdr === "number" ? (
          <span className="text-caption text-neutral-fg3 tabular-nums">
            {t("images.generated.cost", { idr: formatRupiah(data.costIdr) })}
          </span>
        ) : null}
      </div>
      {needsReview ? (
        <p className="text-caption text-neutral-fg2">
          {t("images.safety.needs_reviewHint")}
        </p>
      ) : null}
      <GenerationThumb
        generationId={data.generationId}
        alt={t("images.generated.alt", { engine })}
        width={data.width}
        height={data.height}
      />
    </div>
  );
}

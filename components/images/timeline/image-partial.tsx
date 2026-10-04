"use client";

import type { ImagePartialData } from "@/lib/types/images";

import { GenerationThumb } from "../generation-thumb";
import { useEngineText } from "../use-engine-text";

/**
 * `image.partial`: streamed preview frame. The thumbnail is only shown until
 * the final image of the same generation arrives (`showImage`).
 */
export function ImagePartialEvent({
  data,
  showImage,
}: {
  data: ImagePartialData;
  showImage: boolean;
}) {
  const { t, engineLabel } = useEngineText();
  const n = data.index + 1;
  return (
    <div className="flex flex-col gap-2">
      <span>
        {t("images.generated.partial", {
          n,
          engine: engineLabel(data.engineId),
        })}
      </span>
      {showImage ? (
        <GenerationThumb
          generationId={data.generationId}
          variant="partial"
          index={data.index}
          alt={t("images.generated.partialAlt", { n })}
        />
      ) : null}
    </div>
  );
}

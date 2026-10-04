"use client";

import { useTranslations } from "next-intl";

import type { ChannelOption } from "@/lib/types/campaign";

import type { ProductPhotoInfo } from "../product-picker";
import { useCampaignText } from "../use-campaign-text";
import type { BriefForm } from "../brief/use-brief-form";
import { PresetScene } from "./preset-scene";
import { ratioValue } from "./preset-looks";

const MAX_FRAMES = 2;
/** Frames share one height: at most 12rem, less when the rail is narrow. */
const MAX_HEIGHT_REM = 12;
const GAP_REM = 0.75;

type Frame = {
  key: string;
  label: string;
  ratio: string;
  value: number;
  white: boolean;
  raw: boolean;
};

/**
 * Live preview rail card of the Studio (017 B4): the selected product in the
 * first two chosen channels at their real aspect ratio, on the backdrop and
 * grade of the chosen style. Channels that require a white packshot show the
 * product on white, real-photo channels show the photo as is. A free, rough
 * approximation drawn in the browser; nothing is generated here.
 */
export function LivePreview({
  form,
  thumbs,
  photos,
}: {
  form: BriefForm;
  thumbs: Record<string, string | null>;
  photos?: Record<string, ProductPhotoInfo>;
}) {
  const t = useTranslations("studio.preview");
  const { labelFor, presetLabel } = useCampaignText();
  const { options, state, product } = form;
  const photoUrl = product ? (thumbs[product.skuClusterId] ?? null) : null;
  const info = product ? photos?.[product.skuClusterId] : undefined;
  const cutout =
    product?.cutoutReady && info?.cutoutUrl && info.cutoutBox
      ? { url: info.cutoutUrl, box: info.cutoutBox }
      : null;
  const presetId =
    state.presetId === "auto"
      ? (options.presets.find((p) => p.isDefault)?.presetId ??
        options.presets[0]?.presetId ??
        "auto")
      : state.presetId;
  const preset = options.presets.find((p) => p.presetId === state.presetId);
  const styleName =
    state.presetId === "auto"
      ? presetLabel("auto")
      : presetLabel(state.presetId, preset?.labelKey);

  const chosen: ChannelOption[] = options.channels
    .filter((c) => state.channels.includes(c.id))
    .slice(0, MAX_FRAMES);
  const frames: Frame[] =
    chosen.length > 0
      ? chosen.map((c) => ({
          key: c.id,
          label: labelFor(c.labelKey, c.id),
          ratio: c.ratio,
          value: ratioValue(c.ratio),
          white: c.generationMode === "cutout_on_white",
          raw: c.generationMode === "real_photo_only",
        }))
      : [
          {
            key: "square",
            label: t("square"),
            ratio: "1:1",
            value: 1,
            white: false,
            raw: false,
          },
        ];
  const ratioSum = frames.reduce((sum, f) => sum + f.value, 0);
  const height = `min(${MAX_HEIGHT_REM}rem, calc((100cqw - ${GAP_REM * (frames.length - 1)}rem) / ${ratioSum.toFixed(4)}))`;

  return (
    <section
      aria-labelledby="studio-preview-title"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex items-baseline justify-between gap-2">
        <h2
          id="studio-preview-title"
          className="text-subtitle font-semibold text-neutral-fg1"
        >
          {t("title")}
        </h2>
        <span className="truncate text-caption text-neutral-fg3">
          {styleName}
        </span>
      </div>
      <div className="[container-type:inline-size]">
        <ul className="flex items-end justify-center gap-3">
          {frames.map((frame) => (
            <li key={frame.key} className="flex min-w-0 flex-col gap-1.5">
              <div
                className="overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3"
                style={{ height, aspectRatio: String(frame.value) }}
              >
                {frame.raw && photoUrl ? (
                  // Short-lived read link; next/image would cache it.
                  <img
                    src={photoUrl}
                    alt=""
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="size-full object-cover"
                  />
                ) : (
                  <PresetScene
                    key={`${presetId}-${frame.key}`}
                    presetId={presetId}
                    photoUrl={photoUrl}
                    cutout={cutout}
                    white={frame.white}
                    className="size-full"
                  />
                )}
              </div>
              <p className="flex flex-col text-caption">
                <span className="truncate font-semibold text-neutral-fg1">
                  {frame.label}
                </span>
                <span className="truncate text-neutral-fg3 tabular-nums">
                  {frame.white
                    ? t("ratioWhite", { ratio: frame.ratio })
                    : frame.ratio}
                </span>
              </p>
            </li>
          ))}
        </ul>
      </div>
      <p className="text-caption text-neutral-fg3">
        {product ? t("hint") : t("noProduct")}
      </p>
    </section>
  );
}

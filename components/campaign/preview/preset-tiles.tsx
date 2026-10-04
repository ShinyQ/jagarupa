"use client";

import { useId } from "react";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";
import type { PresetOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { FOCUS_RING_WITHIN } from "../form-bits";
import { useCampaignText } from "../use-campaign-text";
import { PresetScene, type SceneCutout } from "./preset-scene";

/**
 * Style preset picker as 4:5 preview tiles (017 B4): each tile shows the
 * seller's own product photo on the preset's flat backdrop with its grade.
 * "Let JagaRupa choose" shows a 2x2 mosaic of the other presets. Same radio
 * semantics and values as PresetPicker.
 */
export function PresetTiles({
  presets,
  value,
  onChange,
  photoUrl,
  cutout = null,
  disabled = false,
}: {
  presets: PresetOption[];
  value: string;
  onChange: (presetId: string) => void;
  photoUrl: string | null;
  cutout?: SceneCutout | null;
  disabled?: boolean;
}) {
  const t = useTranslations("studio.presets");
  const { presetLabel } = useCampaignText();
  const name = useId();
  const mosaic = presets.slice(0, 4);
  const items = [
    ...presets.map((p) => ({
      id: p.presetId,
      label: presetLabel(p.presetId, p.labelKey),
      isDefault: p.isDefault,
      note: null as string | null,
    })),
    { id: "auto", label: t("auto"), isDefault: false, note: t("autoHint") },
  ];

  return (
    <div
      role="radiogroup"
      aria-label={t("label")}
      className="grid grid-cols-2 gap-3 stagger-in sm:grid-cols-3"
    >
      {items.map((item) => {
        const checked = value === item.id;
        return (
          <label
            key={item.id}
            className={cn(
              "group relative flex cursor-pointer flex-col overflow-hidden rounded-lg border bg-card transition-colors duration-150 ease-jr motion-reduce:transition-none",
              FOCUS_RING_WITHIN,
              checked
                ? "border-primary"
                : "border-neutral-stroke2 hover:border-border-strong",
              disabled && "cursor-not-allowed",
            )}
          >
            <input
              type="radio"
              className="sr-only"
              name={name}
              value={item.id}
              checked={checked}
              disabled={disabled}
              onChange={() => onChange(item.id)}
            />
            {item.id === "auto" ? (
              <span className="grid aspect-[4/5] w-full grid-cols-2 grid-rows-2 gap-px bg-neutral-stroke2">
                {mosaic.map((p) => (
                  <PresetScene
                    key={p.presetId}
                    presetId={p.presetId}
                    photoUrl={photoUrl}
                    cutout={cutout}
                    className="size-full"
                  />
                ))}
              </span>
            ) : (
              <PresetScene
                presetId={item.id}
                photoUrl={photoUrl}
                cutout={cutout}
                className="aspect-[4/5] w-full transition-transform duration-200 ease-jr group-hover:scale-[1.02] motion-reduce:transition-none"
              />
            )}
            <span className="flex min-h-14 flex-col justify-center gap-1 px-3 py-2">
              <span
                className={cn(
                  "line-clamp-2 text-body font-semibold",
                  checked ? "text-brand-foreground" : "text-neutral-fg1",
                )}
              >
                {item.label}
              </span>
              {item.isDefault ? (
                <span className="w-fit rounded-full bg-neutral-bg3 px-2 py-0.5 text-caption font-semibold text-neutral-fg2">
                  {t("default")}
                </span>
              ) : item.note ? (
                <span className="line-clamp-2 text-caption text-neutral-fg3">
                  {item.note}
                </span>
              ) : null}
            </span>
            {checked ? (
              <>
                <span
                  aria-hidden
                  className="pointer-events-none absolute inset-0 rounded-lg border-[3px] border-primary"
                />
                <span
                  aria-hidden
                  className="absolute top-2 right-2 flex size-7 items-center justify-center rounded-full bg-primary text-primary-foreground animate-reveal"
                >
                  <Check strokeWidth={ICON_STROKE_BOLD} className="size-4" />
                </span>
              </>
            ) : null}
          </label>
        );
      })}
    </div>
  );
}

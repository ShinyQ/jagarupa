"use client";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { ReadLink, StylePresetId } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Style preset with its code-rendered preview on the seller's own photo
 * (FR-020, FR-021). In edit mode it toggles and can be made the default.
 */
export function PresetCard({
  presetId,
  preview,
  selected,
  isDefault,
  editable,
  disabled,
  onToggle,
  onMakeDefault,
}: {
  presetId: StylePresetId;
  preview?: ReadLink;
  selected: boolean;
  isDefault: boolean;
  editable?: boolean;
  disabled?: boolean;
  onToggle?: () => void;
  onMakeDefault?: () => void;
}) {
  const t = useTranslations("brand.presets");
  const tb = useTranslations("brand");
  const name = tb(`preset.${presetId}.label`);

  return (
    <li
      className={cn(
        "flex min-w-0 flex-col gap-2",
        !selected && "opacity-70",
      )}
    >
      <div
        className={cn(
          "relative aspect-[4/5] overflow-hidden rounded-lg bg-neutral-bg3",
          isDefault && "outline-3 outline-offset-0 outline-primary",
          !selected && "border border-dashed border-neutral-stroke1",
        )}
      >
        {preview ? (
          <img
            src={preview.url}
            alt={t("preview", { name })}
            loading="lazy"
            decoding="async"
            referrerPolicy="no-referrer"
            className="size-full object-cover"
          />
        ) : (
          <div
            role="img"
            aria-label={t("noPreview")}
            className="flex size-full items-center justify-center text-neutral-fg3"
          >
            <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
          </div>
        )}
        {isDefault ? (
          <Badge
            appearance="filled"
            color="brand"
            size="sm"
            className="absolute top-2 left-2"
          >
            {t("default")}
          </Badge>
        ) : null}
      </div>
      <div className="flex flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-body font-semibold text-neutral-fg1">{name}</span>
          {presetId === "hp_jujur" ? (
            <Badge appearance="tint" color="neutral" size="sm">
              {t("natural")}
            </Badge>
          ) : null}
        </div>
        <p className="text-caption text-neutral-fg2">{tb(`preset.${presetId}.description`)}</p>
        {editable ? (
          <div className="mt-auto flex flex-col pt-1">
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-body text-neutral-fg1">
              <input
                type="checkbox"
                checked={selected}
                disabled={disabled}
                onChange={onToggle}
                className="size-5 accent-primary focus-ring"
              />
              {t("use", { name })}
            </label>
            {selected ? (
              <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-body text-neutral-fg1">
                <input
                  type="radio"
                  name="kit-default-preset"
                  checked={isDefault}
                  disabled={disabled}
                  onChange={onMakeDefault}
                  className="size-5 accent-primary focus-ring"
                />
                {t("setDefault")}
              </label>
            ) : null}
          </div>
        ) : null}
      </div>
    </li>
  );
}

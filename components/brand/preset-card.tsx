"use client";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { ReadLink, StylePresetId } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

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
        "flex flex-col overflow-hidden rounded-md border bg-card",
        selected ? "border-neutral-stroke1" : "border-dashed border-neutral-stroke2 opacity-80",
        isDefault && "border-2 border-primary",
      )}
    >
      <div className="relative aspect-[4/3] bg-neutral-bg3">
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
            <ImageIcon aria-hidden strokeWidth={1.5} className="size-6" />
          </div>
        )}
      </div>
      <div className="flex flex-1 flex-col gap-1 p-2">
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-body font-semibold text-neutral-fg1">{name}</span>
          {isDefault ? (
            <Badge appearance="filled" color="brand" size="sm">
              {t("default")}
            </Badge>
          ) : null}
          {presetId === "hp_jujur" ? (
            <Badge appearance="tint" color="neutral" size="sm">
              {t("natural")}
            </Badge>
          ) : null}
        </div>
        <p className="text-caption text-neutral-fg2">{tb(`preset.${presetId}.description`)}</p>
        {editable ? (
          <div className="mt-auto flex flex-col gap-1 pt-2">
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

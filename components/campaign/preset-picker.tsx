"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import type { PresetOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { useCampaignText } from "./use-campaign-text";

/** Style preset with the brand default pre-selected plus "Biar JagaRupa pilih" (FR-002). */
export function PresetPicker({
  presets,
  value,
  onChange,
  disabled = false,
}: {
  presets: PresetOption[];
  value: string;
  onChange: (presetId: string) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("studio.presets");
  const { presetLabel } = useCampaignText();
  const name = useId();
  const items = [
    ...presets.map((p) => ({
      id: p.presetId,
      label: presetLabel(p.presetId, p.labelKey),
      note: p.isDefault ? t("default") : null,
    })),
    { id: "auto", label: t("auto"), note: t("autoHint") },
  ];

  return (
    <div role="radiogroup" aria-label={t("label")} className="grid gap-2 sm:grid-cols-2">
      {items.map((item) => {
        const checked = value === item.id;
        return (
          <label
            key={item.id}
            className={cn(
              "flex min-h-11 cursor-pointer flex-col justify-center rounded-md border px-3 py-2 transition-colors duration-150 ease-fluent motion-reduce:transition-none has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]",
              checked
                ? "border-primary bg-brand-subtle"
                : "border-neutral-stroke2 bg-card hover:bg-subtle-hover",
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
            <span className="text-body font-semibold text-neutral-fg1">{item.label}</span>
            {item.note ? (
              <span className="text-caption text-neutral-fg3">{item.note}</span>
            ) : null}
          </label>
        );
      })}
    </div>
  );
}

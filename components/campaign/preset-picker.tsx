"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import type { PresetOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { FOCUS_RING_WITHIN } from "./form-bits";
import { useCampaignText } from "./use-campaign-text";

/**
 * Style preset with the brand default pre-selected plus "Biar JagaRupa pilih"
 * (FR-002). `size="lg"` (017 Studio wizard) shows large cards.
 */
export function PresetPicker({
  presets,
  value,
  onChange,
  disabled = false,
  size = "md",
}: {
  presets: PresetOption[];
  value: string;
  onChange: (presetId: string) => void;
  disabled?: boolean;
  size?: "md" | "lg";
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
              "relative flex cursor-pointer flex-col justify-center border transition-colors duration-150 ease-jr motion-reduce:transition-none",
              size === "lg" ? "min-h-24 gap-1 rounded-lg p-4" : "min-h-11 rounded-md px-3 py-2",
              FOCUS_RING_WITHIN,
              checked
                ? "border-primary bg-brand-subtle"
                : "border-neutral-stroke2 bg-card hover:bg-subtle-hover",
              disabled && "cursor-not-allowed",
            )}
          >
            {checked && size === "lg" ? (
              <span
                aria-hidden
                className="pointer-events-none absolute inset-0 rounded-lg border-[3px] border-primary"
              />
            ) : null}
            <input
              type="radio"
              className="sr-only"
              name={name}
              value={item.id}
              checked={checked}
              disabled={disabled}
              onChange={() => onChange(item.id)}
            />
            <span
              className={cn(
                "font-semibold",
                size === "lg" ? "text-subtitle" : "text-body",
                checked && size === "lg" ? "text-brand-subtle-foreground" : "text-neutral-fg1",
              )}
            >
              {item.label}
            </span>
            {item.note ? (
              <span className="text-caption text-neutral-fg3">{item.note}</span>
            ) : null}
          </label>
        );
      })}
    </div>
  );
}

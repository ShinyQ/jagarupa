"use client";

import { useId, useState } from "react";

import { useTranslations } from "next-intl";

import { Check, ChevronDown } from "lucide-react";

import { BRIEF_LIMITS, type ChannelOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { FOCUS_RING_WITHIN } from "./form-bits";
import { useCampaignText } from "./use-campaign-text";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/**
 * Channel catalog with ratio and generation mode (FR-002, FR-037). `chips`
 * (017 Studio wizard) shows full radius 40px chips with the ratio; `cards`
 * also names the generation mode. `popular` (017 B4) shows only those and
 * the selected channels until "More places" opens the rest.
 */
export function ChannelPicker({
  channels,
  value,
  onChange,
  disabled = false,
  layout = "cards",
  popular,
}: {
  channels: ChannelOption[];
  value: string[];
  onChange: (next: string[]) => void;
  disabled?: boolean;
  layout?: "cards" | "chips";
  popular?: readonly string[];
}) {
  const t = useTranslations("studio.channels");
  const { labelFor } = useCampaignText();
  const max = BRIEF_LIMITS.channels.maxItems;
  const selectedModes = new Set(
    channels.filter((c) => value.includes(c.id)).map((c) => c.generationMode),
  );

  function toggle(id: string) {
    if (value.includes(id)) onChange(value.filter((v) => v !== id));
    else if (value.length < max) onChange([...value, id]);
  }

  const chips = layout === "chips";
  const listId = useId();
  const [showAll, setShowAll] = useState(false);
  const isTop = (c: ChannelOption) =>
    !popular || popular.includes(c.id) || value.includes(c.id);
  const hiddenCount = channels.filter((c) => !isTop(c)).length;
  const shown = showAll ? channels : channels.filter(isTop);

  return (
    <div className="flex flex-col gap-2">
      <div
        id={listId}
        role={chips ? "group" : undefined}
        aria-label={chips ? t("label") : undefined}
        className={chips ? "flex flex-wrap gap-2" : "grid gap-2 sm:grid-cols-2"}
      >
        {shown.map((channel) => {
          const checked = value.includes(channel.id);
          const blocked = !checked && value.length >= max;
          if (chips) {
            return (
              <label
                key={channel.id}
                className={cn(
                  "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4 text-body transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  FOCUS_RING_WITHIN,
                  checked
                    ? "border-primary bg-brand-subtle font-semibold text-brand-subtle-foreground"
                    : "border-neutral-stroke1 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
                  (disabled || blocked) && "cursor-not-allowed opacity-70",
                )}
              >
                <input
                  type="checkbox"
                  className="sr-only"
                  checked={checked}
                  disabled={disabled || blocked}
                  onChange={() => toggle(channel.id)}
                />
                {checked ? <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="-ml-1 size-4 shrink-0" /> : null}
                <span>{labelFor(channel.labelKey, channel.id)}</span>
                <span className="font-mono text-caption font-normal text-neutral-fg3 tabular-nums">
                  {channel.ratio}
                </span>
              </label>
            );
          }
          return (
            <label
              key={channel.id}
              className={cn(
                "flex min-h-11 cursor-pointer items-center gap-3 rounded-md border px-3 py-2 transition-colors duration-150 ease-jr motion-reduce:transition-none",
                FOCUS_RING_WITHIN,
                checked
                  ? "border-primary bg-brand-subtle"
                  : "border-neutral-stroke2 bg-card hover:bg-subtle-hover",
                (disabled || blocked) && "cursor-not-allowed opacity-70",
              )}
            >
              <input
                type="checkbox"
                className="peer sr-only"
                checked={checked}
                disabled={disabled || blocked}
                onChange={() => toggle(channel.id)}
              />
              <span
                aria-hidden
                className={cn(
                  "flex size-4 shrink-0 items-center justify-center rounded-[2px] border",
                  checked ? "border-primary bg-primary text-primary-foreground" : "border-neutral-fg3 bg-card",
                )}
              >
                {checked ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-3" /> : null}
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="text-body font-semibold text-neutral-fg1">
                  {labelFor(channel.labelKey, channel.id)}
                </span>
                <span className="text-caption text-neutral-fg3">
                  {t("ratio", { ratio: channel.ratio })}
                  {" \u00b7 "}
                  {t(`mode.${channel.generationMode}`)}
                </span>
              </span>
            </label>
          );
        })}
      </div>
      {hiddenCount > 0 ? (
        <button
          type="button"
          aria-expanded={showAll}
          aria-controls={listId}
          onClick={() => setShowAll((v) => !v)}
          className="inline-flex min-h-11 w-fit items-center gap-1 rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {showAll ? t("fewer") : t("more", { count: hiddenCount })}
          <ChevronDown
            aria-hidden
            strokeWidth={ICON_STROKE}
            className={cn(
              "size-4 transition-transform duration-150 ease-jr motion-reduce:transition-none",
              showAll && "rotate-180",
            )}
          />
        </button>
      ) : null}
      {selectedModes.has("cutout_on_white") ? (
        <p className="text-caption text-neutral-fg2">{t("modeHint.cutout_on_white")}</p>
      ) : null}
      {selectedModes.has("real_photo_only") ? (
        <p className="text-caption text-neutral-fg2">{t("modeHint.real_photo_only")}</p>
      ) : null}
      {value.length >= max ? (
        <p className="text-caption text-neutral-fg3" role="status">
          {t("limit")}
        </p>
      ) : null}
    </div>
  );
}

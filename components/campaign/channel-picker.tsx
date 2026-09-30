"use client";

import { useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { BRIEF_LIMITS, type ChannelOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { useCampaignText } from "./use-campaign-text";

/** Channel catalog with ratio and generation mode (FR-002, FR-037). */
export function ChannelPicker({
  channels,
  value,
  onChange,
  disabled = false,
}: {
  channels: ChannelOption[];
  value: string[];
  onChange: (next: string[]) => void;
  disabled?: boolean;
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

  return (
    <div className="flex flex-col gap-2">
      <div className="grid gap-2 sm:grid-cols-2">
        {channels.map((channel) => {
          const checked = value.includes(channel.id);
          const blocked = !checked && value.length >= max;
          return (
            <label
              key={channel.id}
              className={cn(
                "flex min-h-11 cursor-pointer items-center gap-3 rounded-md border px-3 py-2 transition-colors duration-150 ease-fluent motion-reduce:transition-none has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]",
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
                {checked ? <Check strokeWidth={2.5} className="size-3" /> : null}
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

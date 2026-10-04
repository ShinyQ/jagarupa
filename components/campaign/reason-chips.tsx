"use client";

import { useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { CHIP_IDS, type ChipId } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/** Fixed, localized reason chip catalog (FR-050), toggled per candidate. */
export function ReasonChips({
  value,
  onChange,
  disabled = false,
  label,
}: {
  value: ChipId[];
  onChange: (next: ChipId[]) => void;
  disabled?: boolean;
  label: string;
}) {
  const t = useTranslations("chips");
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {CHIP_IDS.map((chip) => {
        const on = value.includes(chip);
        return (
          <button
            key={chip}
            type="button"
            aria-pressed={on}
            disabled={disabled}
            onClick={() => onChange(on ? value.filter((c) => c !== chip) : [...value, chip])}
            className={cn(
              "inline-flex min-h-11 items-center gap-1.5 rounded-full border px-4 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none disabled:cursor-not-allowed disabled:text-neutral-fg3",
              on
                ? "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground"
                : "border-transparent bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5",
            )}
          >
            {on ? <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-4" /> : null}
            {t(chip)}
          </button>
        );
      })}
    </div>
  );
}

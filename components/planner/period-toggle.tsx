"use client";

import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

export type PeriodView = "month" | "quarter";

/** Segmented pill Bulan / Kuartal (research R16), same look as the default Tabs. */
export function PeriodToggle({
  value,
  onChange,
}: {
  value: PeriodView;
  onChange: (next: PeriodView) => void;
}) {
  const t = useTranslations("planner.period");
  const options: PeriodView[] = ["month", "quarter"];
  return (
    <div
      role="radiogroup"
      aria-label={t("label")}
      className="inline-flex gap-1 rounded-md bg-neutral-bg3 p-1"
    >
      {options.map((option) => {
        const checked = option === value;
        return (
          <button
            key={option}
            type="button"
            role="radio"
            aria-checked={checked}
            onClick={() => onChange(option)}
            className={cn(
              "inline-flex min-h-11 min-w-20 items-center justify-center rounded-[10px] px-4 text-body focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
              checked
                ? "bg-card font-semibold text-neutral-fg1"
                : "text-neutral-fg2 hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5",
            )}
          >
            {t(option)}
          </button>
        );
      })}
    </div>
  );
}

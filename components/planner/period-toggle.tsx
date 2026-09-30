"use client";

import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

export type PeriodView = "month" | "quarter";

/** Segmented control Bulan / Kuartal (research R16). */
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
      className="inline-flex rounded-sm border border-neutral-stroke1 bg-card p-0.5"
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
              "inline-flex min-h-11 min-w-20 items-center justify-center rounded-[3px] px-3 text-body focus-ring transition-colors duration-100 ease-fluent",
              checked
                ? "bg-primary font-semibold text-primary-foreground"
                : "text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
            )}
          >
            {t(option)}
          </button>
        );
      })}
    </div>
  );
}

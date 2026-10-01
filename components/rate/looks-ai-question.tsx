"use client";

import { useTranslations } from "next-intl";

import type { LooksAiAnswer } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

const ANSWERS: readonly LooksAiAnswer[] = ["ai", "real", "unsure"];

/** "Buatan AI atau foto asli?" asked the first time an image is shown (FR-054). */
export function LooksAiQuestion({
  imageLabel,
  value,
  onChange,
  disabled,
}: {
  imageLabel: string;
  value: LooksAiAnswer | undefined;
  onChange: (answer: LooksAiAnswer) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("rate.looksAi");
  return (
    <div role="radiogroup" aria-label={t("groupLabel", { image: imageLabel })} className="flex flex-col gap-1">
      <p className="text-caption font-semibold text-neutral-fg1">{t("question")}</p>
      <div className="flex flex-col gap-1">
        {ANSWERS.map((answer) => {
          const selected = value === answer;
          return (
            <button
              key={answer}
              type="button"
              role="radio"
              aria-checked={selected}
              disabled={disabled}
              onClick={() => onChange(answer)}
              className={cn(
                "min-h-11 rounded-md border px-2 text-body outline-hidden focus-ring transition-colors duration-100 ease-fluent motion-reduce:transition-none disabled:opacity-60",
                selected
                  ? "border-brand-foreground bg-subtle-selected font-semibold text-neutral-fg1"
                  : "border-neutral-stroke1 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
              )}
            >
              {t(answer)}
            </button>
          );
        })}
      </div>
    </div>
  );
}

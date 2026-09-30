"use client";

import { useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

export const WIZARD_STEPS = ["moments", "products", "channels", "look", "review"] as const;
export type WizardStep = (typeof WIZARD_STEPS)[number];

/**
 * Wizard progress (research R16): the calendar is step 1, these five follow,
 * so a plan is confirmed in at most 6 steps (SC-001).
 */
export function WizardSteps({ current }: { current: WizardStep }) {
  const t = useTranslations("planner.wizard");
  const index = WIZARD_STEPS.indexOf(current);
  return (
    <nav aria-label={t("progressLabel")} className="flex flex-col gap-2">
      <p className="text-caption text-neutral-fg3">
        {t("stepOf", { current: index + 2, total: WIZARD_STEPS.length + 1 })}
      </p>
      <ol className="flex items-center gap-1">
        {WIZARD_STEPS.map((step, i) => {
          const done = i < index;
          const active = i === index;
          return (
            <li key={step} className="flex min-w-0 flex-1 flex-col gap-1">
              <span
                aria-hidden
                className={cn("h-1 rounded-full", done || active ? "bg-primary" : "bg-neutral-stroke2")}
              />
              <span
                aria-current={active ? "step" : undefined}
                className={cn(
                  "flex items-center gap-1 truncate text-caption",
                  active ? "font-semibold text-neutral-fg1" : "text-neutral-fg3",
                  active ? "" : "max-sm:sr-only",
                )}
              >
                {done ? <Check aria-hidden strokeWidth={2} className="size-3 shrink-0" /> : null}
                {t(`steps.${step}`)}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

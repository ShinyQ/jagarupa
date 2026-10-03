"use client";

import { useTranslations } from "next-intl";

import { Stepper } from "@/components/ui/stepper";

export const WIZARD_STEPS = ["moments", "products", "channels", "look", "review"] as const;
export type WizardStep = (typeof WIZARD_STEPS)[number];

/**
 * Wizard progress (research R16) on the clay Stepper. The counter follows the
 * five visible segments ("Step 1 of 5"); with the calendar pick before it a
 * plan is still confirmed in at most 6 steps (SC-001).
 */
export function WizardSteps({ current }: { current: WizardStep }) {
  const t = useTranslations("planner.wizard");
  const index = WIZARD_STEPS.indexOf(current);
  return (
    <nav aria-label={t("progressLabel")} className="flex flex-col gap-2">
      <p className="flex flex-wrap items-baseline justify-between gap-x-3 text-caption text-neutral-fg3">
        <span>{t("stepOf", { current: index + 1, total: WIZARD_STEPS.length })}</span>
        <span aria-hidden className="text-subtitle font-semibold text-neutral-fg1 sm:hidden">{t(`steps.${current}`)}</span>
      </p>
      <Stepper
        activeStep={index}
        steps={WIZARD_STEPS.map((step) => ({ label: t(`steps.${step}`) }))}
        className="max-sm:[&>li>span:last-child]:sr-only"
      />
    </nav>
  );
}

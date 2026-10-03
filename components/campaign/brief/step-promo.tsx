"use client";

import Link from "next/link";

import { CalendarRange } from "lucide-react";
import { useTranslations } from "next-intl";

import { Input } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import { PROMO_FIELDS } from "@/lib/campaign/brief-payload";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import {
  BRIEF_LIMITS,
  type CampaignGoal,
  type CampaignOccasion,
  type PromoType,
} from "@/lib/types/campaign";

import { ChannelPicker } from "../channel-picker";
import { ChoiceChips, FieldShell, FormSection } from "../form-bits";
import { useCampaignText } from "../use-campaign-text";
import type { BriefForm } from "./use-brief-form";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const digits = (value: string) => value.replace(/[^\d]/g, "");

/** Step 2, Promo (017 design 4.1): goal and occasion chips, promo type and prices, channels. */
export function StepPromo({ form }: { form: BriefForm }) {
  const t = useTranslations("studio");
  const { labelFor } = useCampaignText();
  const { options, state, patch, visible, req, shownErrors, showErrors } = form;
  const promoFields = PROMO_FIELDS[state.promoType];
  const choices = (items: { id: string; labelKey: string }[]) =>
    items.map((item) => ({
      value: item.id,
      label: labelFor(item.labelKey, item.id),
    }));
  const channelsMissing = showErrors && state.channels.length === 0;

  return (
    <div className="flex flex-col gap-4">
      <FormSection
        title={t("sections.goal")}
        headingLevel={3}
        data-brief-field="goal"
      >
        <FieldShell label={t("goal.label")} required={req("goal")}>
          <ChoiceChips
            name="goal"
            label={t("goal.label")}
            choices={choices(options.goals)}
            value={state.goal}
            onChange={(value) => patch({ goal: value as CampaignGoal })}
          />
        </FieldShell>
        {visible("occasion") ? (
          <div data-brief-field="occasion">
            <FieldShell
              label={t("goal.occasionLabel")}
              hint={t("goal.occasionHint")}
              required={req("occasion")}
            >
              <ChoiceChips
                name="occasion"
                label={t("goal.occasionLabel")}
                choices={choices(options.occasions)}
                value={state.occasion}
                onChange={(value) =>
                  patch({ occasion: value as CampaignOccasion })
                }
              />
            </FieldShell>
          </div>
        ) : null}
      </FormSection>

      {visible("promo") || visible("priceIdr") ? (
        <FormSection
          title={t("sections.promo")}
          hint={t("promo.priceHint")}
          headingLevel={3}
          data-brief-field="promo"
        >
          {visible("priceIdr") ? (
            <FieldShell
              htmlFor="brief-price"
              label={t("promo.price")}
              required={req("priceIdr")}
              error={shownErrors.price}
            >
              <Input
                id="brief-price"
                inputMode="numeric"
                autoComplete="off"
                className="h-11"
                value={state.price}
                aria-invalid={!!shownErrors.price}
                onChange={(e) => patch({ price: digits(e.target.value) })}
              />
            </FieldShell>
          ) : null}
          {visible("promo") ? (
            <>
              <FieldShell label={t("promo.typeLabel")} required={req("promo")}>
                <ChoiceChips
                  name="promoType"
                  label={t("promo.typeLabel")}
                  choices={choices(options.promoTypes)}
                  value={state.promoType}
                  onChange={(value) => patch({ promoType: value as PromoType })}
                />
              </FieldShell>
              <div className="grid gap-3 sm:grid-cols-2">
                {promoFields.includes("percent") ? (
                  <FieldShell
                    htmlFor="brief-percent"
                    label={t("promo.percent")}
                    required
                    error={shownErrors.percent}
                  >
                    <Input
                      id="brief-percent"
                      inputMode="numeric"
                      className="h-11"
                      value={state.percent}
                      aria-invalid={!!shownErrors.percent}
                      onChange={(e) =>
                        patch({ percent: digits(e.target.value).slice(0, 2) })
                      }
                    />
                  </FieldShell>
                ) : null}
                {promoFields.includes("normalPriceIdr") ? (
                  <FieldShell
                    htmlFor="brief-normal"
                    label={t("promo.normalPrice")}
                    required
                    error={shownErrors.normalPrice}
                  >
                    <Input
                      id="brief-normal"
                      inputMode="numeric"
                      className="h-11"
                      value={state.normalPrice}
                      aria-invalid={!!shownErrors.normalPrice}
                      onChange={(e) =>
                        patch({ normalPrice: digits(e.target.value) })
                      }
                    />
                  </FieldShell>
                ) : null}
                {promoFields.includes("promoPriceIdr") ? (
                  <FieldShell
                    htmlFor="brief-promo"
                    label={t("promo.promoPrice")}
                    required
                    error={shownErrors.promoPrice}
                  >
                    <Input
                      id="brief-promo"
                      inputMode="numeric"
                      className="h-11"
                      value={state.promoPrice}
                      aria-invalid={!!shownErrors.promoPrice}
                      onChange={(e) =>
                        patch({ promoPrice: digits(e.target.value) })
                      }
                    />
                  </FieldShell>
                ) : null}
                {promoFields.includes("startDate") ? (
                  <FieldShell
                    htmlFor="brief-start"
                    label={t("promo.startDate")}
                    error={shownErrors.startDate}
                  >
                    <Input
                      id="brief-start"
                      type="date"
                      className="h-11"
                      value={state.startDate}
                      aria-invalid={!!shownErrors.startDate}
                      onChange={(e) => patch({ startDate: e.target.value })}
                    />
                  </FieldShell>
                ) : null}
                {promoFields.includes("endDate") ? (
                  <FieldShell
                    htmlFor="brief-end"
                    label={t("promo.endDate")}
                    error={shownErrors.endDate}
                  >
                    <Input
                      id="brief-end"
                      type="date"
                      className="h-11"
                      value={state.endDate}
                      min={state.startDate || undefined}
                      aria-invalid={!!shownErrors.endDate}
                      onChange={(e) => patch({ endDate: e.target.value })}
                    />
                  </FieldShell>
                ) : null}
              </div>
              {state.promoType !== "none" ? (
                <FieldShell
                  htmlFor="brief-headline"
                  label={t("promo.headline")}
                  hint={t("promo.headlineHint")}
                  counter={t("counter", {
                    count: state.headline.length,
                    max: BRIEF_LIMITS.promoHeadline.maxLength,
                  })}
                >
                  <Input
                    id="brief-headline"
                    className="h-11"
                    maxLength={BRIEF_LIMITS.promoHeadline.maxLength}
                    value={state.headline}
                    onChange={(e) => patch({ headline: e.target.value })}
                  />
                </FieldShell>
              ) : null}
            </>
          ) : null}
        </FormSection>
      ) : null}

      <FormSection
        title={t("sections.channels")}
        hint={t("channels.hint")}
        headingLevel={3}
        data-brief-field="channels"
      >
        <ChannelPicker
          channels={options.channels}
          value={state.channels}
          onChange={(channels) => patch({ channels })}
          layout="chips"
        />
        {channelsMissing ? (
          <ValidationMessage message={t("steps.errors.channels")} />
        ) : null}
      </FormSection>

      <p className="flex flex-wrap items-center gap-x-2 text-caption text-neutral-fg3">
        <CalendarRange aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        {t("steps.usePlanHint")}
        <Link
          href={PLANNER_HREF}
          className="inline-flex min-h-11 items-center rounded-md font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
        >
          {t("steps.usePlan")}
        </Link>
      </p>
    </div>
  );
}

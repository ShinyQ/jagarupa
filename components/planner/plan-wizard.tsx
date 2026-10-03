"use client";

import { useState, useTransition } from "react";

import dynamic from "next/dynamic";
import Link from "next/link";

import { Check, CheckCircle2, ImageIcon, TriangleAlert } from "lucide-react";

import { ChannelPicker } from "@/components/campaign/channel-picker";
import { FOCUS_RING_WITHIN, FormSection } from "@/components/campaign/form-bits";
import { Button, buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { createPlan } from "@/lib/actions/planner/create-plan";
import { patchPlan } from "@/lib/actions/planner/patch-plan";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { formatPlanDate, isLateOccurrence, isPlannable, monthOf, periodFor } from "@/lib/planner/format";
import type { ChannelOption, PresetOption, ProductOption } from "@/lib/types/campaign";
import type { ImageEngineList } from "@/lib/types/images";
import { type Occurrence, type Plan, PLANNER_LIMITS } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { ActionBar } from "./action-bar";
import { type LookChoice, SeriesLookCard } from "./series-look-card";
import { usePlannerText } from "./use-planner-text";
import { WIZARD_STEPS, type WizardStep, WizardSteps } from "./wizard-steps";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

// The review step loads on demand to keep the seller first-load JS budget (FR-032).
const PlanReview = dynamic(() => import("./plan-review").then((m) => m.PlanReview));

function ProductMultiPicker({
  products,
  thumbs,
  value,
  onChange,
}: {
  products: ProductOption[];
  thumbs: Record<string, string | null>;
  value: string[];
  onChange: (next: string[]) => void;
}) {
  const { t, root } = usePlannerText();
  return (
    <div role="group" aria-label={t("wizard.steps.products")} className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      {products.map((product) => {
        const checked = value.includes(product.skuClusterId);
        const thumb = thumbs[product.skuClusterId];
        return (
          <label
            key={product.skuClusterId}
            className={cn(
              "group relative flex cursor-pointer flex-col gap-2 rounded-lg",
              FOCUS_RING_WITHIN,
            )}
          >
            <input
              type="checkbox"
              className="sr-only"
              checked={checked}
              onChange={() =>
                onChange(
                  checked ? value.filter((id) => id !== product.skuClusterId) : [...value, product.skuClusterId],
                )
              }
            />
            <span
              className={cn(
                "relative block aspect-square w-full overflow-hidden rounded-lg bg-neutral-bg3 transition-[outline-color] duration-150 ease-jr motion-reduce:transition-none",
                checked ? "outline-3 outline-primary" : "outline-3 outline-transparent group-hover:outline-neutral-stroke1",
              )}
            >
              {thumb ? (
                // Short-lived read link; next/image would cache it.
                <img
                  src={thumb}
                  alt={root("studio.product.coverAlt", { name: product.name })}
                  loading="lazy"
                  decoding="async"
                  referrerPolicy="no-referrer"
                  className="size-full object-cover"
                />
              ) : (
                <span className="flex size-full items-center justify-center text-neutral-fg3">
                  <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
                </span>
              )}
              {checked ? (
                <span className="absolute top-2 right-2 flex size-7 items-center justify-center rounded-full bg-primary text-primary-foreground">
                  <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-4" />
                </span>
              ) : null}
            </span>
            <span className="flex min-h-11 flex-col gap-0.5 px-0.5">
              <span className="line-clamp-2 text-body font-semibold text-neutral-fg1">{product.name}</span>
              {product.cutoutReady ? (
                <span className="inline-flex items-center gap-1 text-caption text-status-success-fg">
                  <CheckCircle2 aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
                  {root("studio.product.ready")}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-caption text-status-warning-fg">
                  <TriangleAlert aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
                  {root(`studio.product.notReady.${product.notReadyReason ?? "cutout_missing"}`)}
                </span>
              )}
            </span>
          </label>
        );
      })}
    </div>
  );
}

function MomentPicker({
  occurrences,
  today,
  value,
  onChange,
}: {
  occurrences: Occurrence[];
  today: string;
  value: string[];
  onChange: (next: string[]) => void;
}) {
  const { t, locale, momentName } = usePlannerText();
  const plannable = occurrences.filter((o) => isPlannable(o, today));
  if (plannable.length === 0) return <p className="text-body text-neutral-fg2">{t("wizard.noMoments")}</p>;
  return (
    <ul className="overflow-hidden rounded-lg border border-neutral-stroke2">
      {plannable.map((occurrence) => {
        const checked = value.includes(occurrence.occurrenceId);
        return (
          <li key={occurrence.occurrenceId} className="border-b border-neutral-stroke2 last:border-b-0">
            <label
              className={cn(
                "flex min-h-16 cursor-pointer items-center gap-3 px-4 py-2.5 transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none",
                FOCUS_RING_WITHIN,
                checked && "bg-brand-subtle",
              )}
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={checked}
                onChange={() =>
                  onChange(
                    checked
                      ? value.filter((id) => id !== occurrence.occurrenceId)
                      : [...value, occurrence.occurrenceId],
                  )
                }
              />
              <span
                aria-hidden
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-sm border-2",
                  checked ? "border-primary bg-primary text-primary-foreground" : "border-neutral-stroke1 bg-card",
                )}
              >
                {checked ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-4" /> : null}
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="text-body font-semibold text-neutral-fg1">{momentName(occurrence)}</span>
                <span className="text-caption text-neutral-fg3">
                  {formatPlanDate(occurrence.date, locale, "long")}
                  {occurrence.dateStatus === "unverified" ? ` \u00b7 ${t("calendar.unverified")}` : ""}
                  {occurrence.coveredByPlan ? ` \u00b7 ${t("calendar.covered")}` : ""}
                  {isLateOccurrence(occurrence, today) ? ` \u00b7 ${t("item.late")}` : ""}
                </span>
              </span>
            </label>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Plan wizard (US2, T044): moments, products, channels, series look, then
 * review and confirm. The draft is created when leaving the look step.
 */
export function PlanWizard({
  occurrences,
  initialSelected,
  today,
  products,
  thumbs,
  channels,
  presets,
  maxItems,
  canEdit,
  engineCatalog = null,
}: {
  occurrences: Occurrence[];
  initialSelected: string[];
  today: string;
  products: ProductOption[];
  thumbs: Record<string, string | null>;
  channels: ChannelOption[];
  presets: PresetOption[];
  maxItems: number;
  canEdit: boolean;
  engineCatalog?: ImageEngineList | null;
}) {
  const { t, error: errorText, momentName } = usePlannerText();
  const known = new Set(occurrences.filter((o) => isPlannable(o, today)).map((o) => o.occurrenceId));
  const [step, setStep] = useState<WizardStep>("moments");
  const [moments, setMoments] = useState<string[]>(initialSelected.filter((id) => known.has(id)));
  const [skus, setSkus] = useState<string[]>(() => {
    const ready = products.filter((p) => p.cutoutReady);
    return ready.length === 1 ? [ready[0].skuClusterId] : [];
  });
  const [picked, setPicked] = useState<string[]>(() => {
    const suggested = new Set(
      occurrences
        .filter((o) => initialSelected.includes(o.occurrenceId))
        .flatMap((o) => o.suggestedChannels ?? []),
    );
    return channels.filter((c) => suggested.has(c.id)).map((c) => c.id).slice(0, 3);
  });
  const [look, setLook] = useState<LookChoice>({
    presetId: presets.find((p) => p.isDefault)?.presetId ?? "auto",
    useStorePhotos: false,
  });
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const selectedOccurrences = occurrences.filter((o) => moments.includes(o.occurrenceId));
  const period = periodFor(
    selectedOccurrences.map((o) => o.date).filter((d): d is string => !!d),
    monthOf(today),
  );
  const itemCount = moments.length * skus.length;
  const productNames = Object.fromEntries(products.map((p) => [p.skuClusterId, p.name]));
  const index = WIZARD_STEPS.indexOf(step);

  const valid: Record<WizardStep, boolean> = {
    moments: moments.length > 0 && period !== null,
    products:
      skus.length > 0 &&
      skus.length <= PLANNER_LIMITS.maxProductsPerPlan &&
      itemCount <= maxItems,
    channels: picked.length > 0,
    look: canEdit,
    review: true,
  };

  function createDraft() {
    if (!period) return;
    setError(null);
    startTransition(async () => {
      const created = await createPlan({
        period,
        occurrenceIds: moments,
        productSkuClusterIds: skus,
        channels: picked,
      });
      if (!created.ok) {
        setError(created.error);
        return;
      }
      let draft = created.data;
      const current = draft.seriesLook;
      if (current.presetId !== look.presetId || current.useStorePhotos !== look.useStorePhotos) {
        const patched = await patchPlan(draft.planId, draft.etag, {
          seriesLook: { ...current, presetId: look.presetId, useStorePhotos: look.useStorePhotos },
        });
        if (patched.ok) draft = patched.data;
        else setError(patched.error);
      }
      setPlan(draft);
      setStep("review");
    });
  }

  function next() {
    if (step === "look") {
      createDraft();
      return;
    }
    setError(null);
    setStep(WIZARD_STEPS[Math.min(index + 1, WIZARD_STEPS.length - 1)]);
  }

  if (products.length === 0) {
    return (
      <EmptyState
        icon={ImageIcon}
        title={t("wizard.noProducts")}
        description={t("wizard.noProductsBody")}
        className="rounded-lg border border-neutral-stroke2 bg-card"
        action={
          <Link href="/app/library" className={buttonVariants({ size: "lg" })}>
            {t("wizard.toLibrary")}
          </Link>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <WizardSteps current={step} />

      {step === "moments" ? (
        <FormSection title={t("wizard.steps.moments")} hint={t("wizard.momentsHint")}>
          <MomentPicker occurrences={occurrences} today={today} value={moments} onChange={setMoments} />
          {moments.length > 0 && !period ? (
            <MessageBar intent="warning">{t("calendar.spanTooLong", { max: PLANNER_LIMITS.maxMonths })}</MessageBar>
          ) : null}
          <Link
            href={PLANNER_HREF}
            className="inline-flex min-h-11 items-center self-start rounded-sm text-body font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("wizard.backToCalendar")}
          </Link>
        </FormSection>
      ) : null}

      {step === "products" ? (
        <FormSection title={t("wizard.steps.products")} hint={t("wizard.productsHint")}>
          <ProductMultiPicker products={products} thumbs={thumbs} value={skus} onChange={setSkus} />
          {itemCount > maxItems ? (
            <MessageBar intent="warning">{t("wizard.tooManyItems", { max: maxItems })}</MessageBar>
          ) : null}
        </FormSection>
      ) : null}

      {step === "channels" ? (
        <FormSection title={t("wizard.steps.channels")} hint={t("wizard.channelsHint")}>
          <ChannelPicker channels={channels} value={picked} onChange={setPicked} />
        </FormSection>
      ) : null}

      {step === "look" ? (
        <>
          <SeriesLookCard presets={presets} value={look} onChange={setLook} disabled={pending} />
          <MessageBar intent="info">
            {t("wizard.summary", {
              items: itemCount,
              moments: selectedOccurrences.map((o) => momentName(o)).join(", "),
            })}
          </MessageBar>
          {!canEdit ? <MessageBar intent="warning">{t("review.noPermission")}</MessageBar> : null}
        </>
      ) : null}

      {step === "review" && plan ? (
        <PlanReview
          initialPlan={plan}
          products={productNames}
          thumbs={thumbs}
          channels={channels}
          presets={presets}
          canEdit={canEdit}
          productOptions={products}
          engineCatalog={engineCatalog}
          today={today}
        />
      ) : null}

      {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}

      {step !== "review" ? (
        <ActionBar>
          <div className="min-w-0 flex-1" role="status" aria-live="polite">
            <p className="text-body font-semibold text-neutral-fg1">{t("wizard.itemsCount", { count: itemCount })}</p>
            <p className="text-caption text-neutral-fg3">{t("wizard.creditsLater")}</p>
          </div>
          <div className="flex gap-2">
            {index > 0 ? (
              <Button
                type="button"
                variant="secondary"
                size="lg"
                onClick={() => setStep(WIZARD_STEPS[index - 1])}
                disabled={pending}
              >
                {t("wizard.back")}
              </Button>
            ) : null}
            <Button
              type="button"
              size="lg"
              className="flex-1 sm:min-w-40 sm:flex-none"
              onClick={next}
              disabled={!valid[step] || pending}
            >
              {pending ? t("wizard.creating") : step === "look" ? t("wizard.createDraft") : t("wizard.next")}
            </Button>
          </div>
        </ActionBar>
      ) : null}
    </div>
  );
}

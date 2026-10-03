"use client";

import { useEffect, useRef, useState } from "react";

import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";

import { ArrowLeft, ArrowRight, Loader2 } from "lucide-react";
import { useTranslations } from "next-intl";

import {
  PageGrid,
  PageGridAside,
  PageGridMain,
} from "@/components/layout/page-grid";
import { PlaybookAskProvider } from "@/components/rules/playbook-ask-provider";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { Stepper } from "@/components/ui/stepper";
import {
  BRIEF_STEP_COUNT,
  BRIEF_STEPS,
  type BriefStep,
  MORE_OPTIONS_FIELDS,
  parseBriefStep,
  stepOfField,
} from "@/lib/campaign/brief-steps";
import type { ImageEngineList } from "@/lib/types/images";
import { cn } from "@/lib/utils";

import type { ProductPhotoInfo } from "../product-picker";
import { StepProduct } from "./step-product";
import { type BriefFormProps, useBriefForm } from "./use-brief-form";

// Shown only after a refusal; lazy so the Studio first load stays in budget.
// Desktop-only summary column; lazy so the Studio first load stays inside the
// FR-032 budget on phones.
// Step 3 loads in its own chunk (FR-032 budget). It mounts as soon as it
// arrives and stays mounted; Start stays disabled until its engine picker has
// reported, so a brief can never go out without the step 3 inputs.
// Step 2 has no mount effects (all state lives in useBriefForm), so it can load
// in its own chunk too; validation and payload do not depend on it mounting.
const StepPromo = dynamic(
  () => import("./step-promo").then((m) => m.StepPromo),
  {
    loading: () => (
      <div className="flex flex-col gap-3" aria-hidden>
        <div className="h-24 skeleton-shimmer rounded-lg" />
        <div className="h-24 skeleton-shimmer rounded-lg" />
      </div>
    ),
  },
);
const StepStyle = dynamic(
  () => import("./step-style").then((m) => m.StepStyle),
  {
    loading: () => (
      <div className="flex flex-col gap-3" aria-hidden>
        <div className="h-28 skeleton-shimmer rounded-lg" />
        <div className="h-14 skeleton-shimmer rounded-lg" />
      </div>
    ),
  },
);
const BriefSummary = dynamic(() =>
  import("./brief-summary").then((m) => m.BriefSummary),
);
// Desktop rail live preview (017 B4): composited product on the style
// backdrop; lazy so the Studio first load does not grow.
const LivePreview = dynamic(
  () => import("../preview/live-preview").then((m) => m.LivePreview),
  {
    loading: () => (
      <div className="h-72 skeleton-shimmer rounded-lg" aria-hidden />
    ),
  },
);
const RefusalBanner = dynamic(() =>
  import("../refusal-banner").then((m) => m.RefusalBanner),
);

const HEADING = "@heading";
const FOCUSABLE =
  'input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])';

/** Input id of a single field (client checks and refusal paths such as `promo.promoPriceIdr`). */
const FIELD_INPUT_ID: Record<string, string> = {
  price: "brief-price",
  priceIdr: "brief-price",
  percent: "brief-percent",
  "promo.percent": "brief-percent",
  normalPrice: "brief-normal",
  "promo.normalPriceIdr": "brief-normal",
  promoPrice: "brief-promo",
  "promo.promoPriceIdr": "brief-promo",
  startDate: "brief-start",
  "promo.startDate": "brief-start",
  endDate: "brief-end",
  "promo.endDate": "brief-end",
  headline: "brief-headline",
  "promo.headline": "brief-headline",
  keyMessage: "brief-key-message",
};

/** `data-brief-field` box of the fields that share a section. */
const FIELD_BOX: Record<string, string> = {
  promoType: "promo",
  showHalalMark: "display",
  showRegistration: "display",
  registrationDisplay: "display",
  useStorePhotos: "display",
  styleReferenceAssetIds: "styleRefs",
  styleMemory: "styleRefs",
  imageEngine: "engine",
  allowFallback: "engine",
};

function isShown(el: Element): boolean {
  return el.getClientRects().length > 0;
}

/** Focuses the input of a field or path inside `root`; false while it is not rendered yet. */
function focusField(root: HTMLElement, target: string): boolean {
  let el: HTMLElement | null = null;
  const id = FIELD_INPUT_ID[target];
  if (id) el = document.getElementById(id);
  if (!el) {
    const top = /^([A-Za-z]+)/.exec(target)?.[1] ?? target;
    const box = root.querySelector<HTMLElement>(
      `[data-brief-field="${FIELD_BOX[top] ?? top}"]`,
    );
    if (box) {
      const index = Number(/\[(\d{1,2})\]/.exec(target)?.[1] ?? Number.NaN);
      const inputs = [...box.querySelectorAll<HTMLElement>(FOCUSABLE)];
      el =
        (Number.isInteger(index)
          ? box.querySelectorAll<HTMLElement>(
              'input[type="text"], input:not([type])',
            )[index]
          : null) ??
        box.querySelector<HTMLElement>("input:checked") ??
        box.querySelector<HTMLElement>('[aria-invalid="true"]') ??
        inputs[0] ??
        null;
    }
  }
  if (!el || !isShown(el)) return false;
  el.focus();
  return true;
}

export type BriefWizardProps = BriefFormProps & {
  catalog: ImageEngineList | null;
  thumbs: Record<string, string | null>;
  /** Cover photo facts per product (count, quality, cutout) for tiles and previews. */
  photos?: Record<string, ProductPhotoInfo>;
};

/**
 * Studio brief as a 3-step wizard (017 design 4.1): Product, Promo, Style.
 * The step lives in `?step=` (shallow history entries, so browser back
 * works); every step stays mounted and only the current one is shown, so all
 * steps share one state and produce the payload of the single page form.
 * Next checks the current step; Start checks all of them and routes a client
 * or server field error to the step that owns the field.
 */
export function BriefWizard({
  catalog,
  thumbs,
  photos,
  ...props
}: BriefWizardProps) {
  const t = useTranslations("studio");
  const searchParams = useSearchParams();
  const rootRef = useRef<HTMLFormElement>(null);
  const topRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const pendingFocus = useRef<string | null>(null);
  const [focusNonce, setFocusNonce] = useState(0);
  // Step slide direction for animate-step-in (back slides in from the left).
  const [backward, setBackward] = useState(false);
  // Steps a failed Next or Start (client check or server field error) routed
  // the seller to; shown in crimson on the stepper until they pass that step.
  const [flagged, setFlagged] = useState<ReadonlySet<BriefStep>>(
    () => new Set(),
  );

  const form = useBriefForm(props, (field, path) => routeToField(field, path));
  const [initialStep] = useState<BriefStep>(form.initialStep);
  // "More options" starts open when a prefilled brief already uses one of its fields.
  const [moreOpen, setMoreOpen] = useState(
    () =>
      form.state.facts.some((f) => f.trim()) ||
      form.state.claims.some((c) => c.trim()) ||
      !!form.state.keyMessage.trim() ||
      form.pins.length > 0,
  );
  const step = form.resolveStep(
    parseBriefStep(searchParams.get("step")) ?? initialStep,
  );
  const stepId = BRIEF_STEPS[step - 1];

  useEffect(() => {
    const target = pendingFocus.current;
    const root = rootRef.current;
    if (!target || !root) return;
    if (target === HEADING) {
      const heading = headingRef.current;
      if (!heading || !isShown(heading)) return;
      heading.focus({ preventScroll: true });
      topRef.current?.scrollIntoView({ block: "start" });
      pendingFocus.current = null;
      return;
    }
    if (focusField(root, target)) pendingFocus.current = null;
  }, [focusNonce, step, moreOpen]);

  function goTo(next: BriefStep, focus: string = HEADING) {
    pendingFocus.current = focus;
    setFocusNonce((n) => n + 1);
    if (next === step) return;
    setBackward(next < step);
    const params = new URLSearchParams(searchParams.toString());
    params.set("step", String(next));
    window.history.pushState(null, "", `?${params.toString()}`);
  }

  function routeToField(field: string, path: string | null) {
    const top = /^([A-Za-z]+)/.exec(field)?.[1] ?? field;
    if (MORE_OPTIONS_FIELDS.has(top)) setMoreOpen(true);
    const owner = stepOfField(field);
    setFlagged((prev) => (prev.has(owner) ? prev : new Set(prev).add(owner)));
    goTo(owner, path ?? field);
  }

  function clearFlag(passed: BriefStep) {
    setFlagged((prev) => {
      if (!prev.has(passed)) return prev;
      const next = new Set(prev);
      next.delete(passed);
      return next;
    });
  }

  /** Opens step `next`, or the first earlier step that still has an issue (rule 4). */
  function jumpTo(next: BriefStep) {
    for (let earlier = 1; earlier < next; earlier++) {
      const field = form.validateStep(earlier as BriefStep);
      if (field) {
        routeToField(field, null);
        return;
      }
    }
    goTo(next);
  }

  function onNext() {
    const field = form.validateStep(step);
    if (field) {
      routeToField(field, null);
      return;
    }
    clearFlag(step);
    if (step < BRIEF_STEP_COUNT) jumpTo((step + 1) as BriefStep);
  }

  function onBack() {
    if (step > 1) goTo((step - 1) as BriefStep);
  }

  /** Start re-checks every step, so old flags clear and fresh ones are set by the checks. */
  function onStart() {
    setFlagged(new Set());
    form.onStart();
  }

  const startDisabled =
    !form.estimateReady || !form.startEnabled || form.starting;

  return (
    <PlaybookAskProvider>
      <form
        ref={rootRef}
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          if (step < BRIEF_STEP_COUNT) onNext();
          else if (form.startEnabled) onStart();
        }}
      >
        <PageGrid variant="8-4">
          <PageGridMain className="gap-4">
            <div ref={topRef} className="flex scroll-mt-20 flex-col gap-3">
              <Stepper
                steps={BRIEF_STEPS.map((id) => ({ label: t(`steps.${id}`) }))}
                activeStep={step - 1}
                errorSteps={[...flagged].map((s) => s - 1)}
                errorLabel={t("steps.needsAttention")}
              />
              <div className="flex flex-col gap-1">
                <p className="text-caption text-neutral-fg3">
                  {t("steps.stepOf", {
                    current: step,
                    total: BRIEF_STEP_COUNT,
                  })}
                </p>
                <h2
                  ref={headingRef}
                  tabIndex={-1}
                  className="text-title2 text-neutral-fg1 outline-hidden"
                >
                  {t(`steps.titles.${stepId}`)}
                </h2>
                <p className="text-caption text-neutral-fg3">
                  {t("noPromptNote")}
                </p>
              </div>
            </div>

            {!form.canStart ? (
              <MessageBar intent="warning">{t("noPermission")}</MessageBar>
            ) : null}
            {form.refusal ? (
              <RefusalBanner
                error={form.refusal}
                onDismiss={form.dismissRefusal}
              />
            ) : null}
            {form.showErrors && form.hasFieldErrors ? (
              <MessageBar intent="error">{t("fixErrors")}</MessageBar>
            ) : null}

            {BRIEF_STEPS.map((id, index) => (
              <section
                key={id}
                aria-label={t(`steps.${id}`)}
                hidden={step !== index + 1}
                className={cn(
                  "animate-step-in",
                  backward && "[--step-from:-8px]",
                )}
              >
                {id === "product" ? (
                  <StepProduct
                    form={form}
                    thumbs={thumbs}
                    photos={photos}
                  />
                ) : null}
                {id === "promo" ? <StepPromo form={form} /> : null}
                {id === "style" ? (
                  <StepStyle
                    form={form}
                    catalog={catalog}
                    thumbs={thumbs}
                    photos={photos}
                    moreOpen={moreOpen}
                    onMoreOpenChange={setMoreOpen}
                  />
                ) : null}
              </section>
            ))}

            <div
              className={cn(
                // Mobile: the bottom nav is hidden on the Studio wizard, so
                // `bottom-above-nav` resolves to 0 and pads the bar for the safe
                // area; on routes with the nav it sits above it with 24px of
                // bottom padding to clear the raised Create button.
                "sticky bottom-above-nav z-20 -mx-4 border-t border-neutral-stroke2 bg-card px-4 pt-3 pb-6 sm:-mx-6 sm:px-6",
                "md:bottom-0 md:mx-0 md:pt-3 md:pb-[calc(0.75rem+env(safe-area-inset-bottom))]",
                step < BRIEF_STEP_COUNT
                  ? "md:static md:border-0 md:bg-transparent md:px-0 md:pt-0 md:pb-0"
                  : "md:rounded-lg md:border md:px-4",
              )}
            >
              <div className="flex items-center gap-3">
                {step > 1 ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="lg"
                    onClick={onBack}
                  >
                    <ArrowLeft aria-hidden />
                    {t("steps.back")}
                  </Button>
                ) : null}
                {step < BRIEF_STEP_COUNT ? (
                  <Button
                    type="button"
                    size="lg"
                    className="flex-1 md:ml-auto md:min-w-40 md:flex-none"
                    onClick={onNext}
                  >
                    {t("steps.next")}
                    <ArrowRight aria-hidden />
                  </Button>
                ) : (
                  <Button
                    type="button"
                    size="lg"
                    className="flex-1 md:ml-auto md:min-w-48 md:flex-none"
                    disabled={startDisabled}
                    onClick={onStart}
                  >
                    {form.starting ? (
                      <Loader2
                        aria-hidden
                        className="animate-spin motion-reduce:animate-none"
                      />
                    ) : null}
                    {form.starting ? t("starting") : t("start")}
                  </Button>
                )}
              </div>
            </div>
          </PageGridMain>

          <PageGridAside sticky hideOnMobile>
            <LivePreview form={form} thumbs={thumbs} photos={photos} />
            <BriefSummary
              form={form}
              thumbs={thumbs}
              step={step}
              onJump={jumpTo}
            />
          </PageGridAside>
        </PageGrid>
      </form>
    </PlaybookAskProvider>
  );
}

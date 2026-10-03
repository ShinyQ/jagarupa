"use client";

import { useId } from "react";

import dynamic from "next/dynamic";

import { ChevronDown, SlidersHorizontal } from "lucide-react";
import { useTranslations } from "next-intl";

import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import { BRIEF_LIMITS } from "@/lib/types/campaign";
import type { ImageEngineList } from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { FieldShell, FormSection } from "../form-bits";
import type { ProductPhotoInfo } from "../product-picker";
import { refusalField } from "../refusal-field";
import { TextListField } from "../text-list-field";
import type { BriefForm } from "./use-brief-form";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// "More options" sections still mount right away (the engine choice and style
// references feed the brief), but their code loads in separate chunks so the
// Studio first load stays inside the FR-032 budget.
const EstimateBar = dynamic(() =>
  import("../estimate-bar").then((m) => m.EstimateBar),
);
const EnginePicker = dynamic(() =>
  import("@/components/images/engine-picker").then((m) => m.EnginePicker),
);
const ClaimsField = dynamic(() =>
  import("../claims-field").then((m) => m.ClaimsField),
);
const RegulatedToggles = dynamic(() =>
  import("../regulated-toggles").then((m) => m.RegulatedToggles),
);
const StyleReferences = dynamic(() =>
  import("./style-references").then((m) => m.StyleReferences),
);

// Preset preview tiles (017 B4): composited product per style; own chunk.
const PresetTiles = dynamic(
  () => import("../preview/preset-tiles").then((m) => m.PresetTiles),
  {
    loading: () => (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-hidden>
        {[0, 1, 2].map((i) => (
          <div key={i} className="aspect-[4/5] rounded-lg skeleton-shimmer" />
        ))}
      </div>
    ),
  },
);

// Shown only after a pre-check; lazy so the Studio first load stays in budget.
const PrecheckPanel = dynamic(() =>
  import("../precheck-panel").then((m) => m.PrecheckPanel),
);

/**
 * Step 3, Style (017 design 4.1): preset preview tiles (B4), then "More options" (story,
 * claims, display, style references, languages, engine), the pre-check
 * verdict and the credit estimate. Every section stays mounted while closed
 * so the engine choice and style references keep feeding the brief.
 */
export function StepStyle({
  form,
  catalog,
  thumbs,
  photos,
  moreOpen,
  onMoreOpenChange,
}: {
  form: BriefForm;
  catalog: ImageEngineList | null;
  thumbs: Record<string, string | null>;
  photos?: Record<string, ProductPhotoInfo>;
  moreOpen: boolean;
  onMoreOpenChange: (open: boolean) => void;
}) {
  const t = useTranslations("studio");
  const panelId = useId();
  const {
    options,
    state,
    patch,
    visible,
    req,
    product,
    styleRefs,
    skipsGeneration,
    refusal,
    majorsOpen,
  } = form;

  const showDetails =
    visible("facts") || visible("claims") || visible("keyMessage");
  const showDisplay =
    visible("showHalalMark") ||
    visible("showRegistration") ||
    visible("useStorePhotos");
  const showEngine = visible("imageEngine") && !!catalog && !skipsGeneration;
  const hasMore =
    showDetails ||
    showDisplay ||
    !!styleRefs ||
    visible("languages") ||
    showEngine;
  // Options set away from their defaults, shown on the closed "More options" row.
  const changed = [
    state.facts.some((f) => f.trim()),
    state.claims.some((c) => c.trim()),
    !!state.keyMessage.trim(),
    state.showHalalMark,
    state.showRegistration !== "none",
    state.useStorePhotos,
    form.pins.length > 0,
    state.english,
  ].filter(Boolean).length;
  const refusalAt = refusal ? refusalField(refusal) : null;
  const photo = product ? photos?.[product.skuClusterId] : undefined;
  const cutout =
    product?.cutoutReady && photo?.cutoutUrl && photo.cutoutBox
      ? { url: photo.cutoutUrl, box: photo.cutoutBox }
      : null;

  return (
    <div className="flex flex-col gap-4">
      {visible("presetId") ? (
        <div data-brief-field="presetId" className="flex flex-col gap-3">
          <p className="text-body text-neutral-fg2">{t("presets.hint")}</p>
          <PresetTiles
            presets={options.presets}
            value={state.presetId}
            onChange={(presetId) => patch({ presetId })}
            photoUrl={product ? (thumbs[product.skuClusterId] ?? null) : null}
            cutout={cutout}
          />
        </div>
      ) : null}

      {hasMore ? (
        <div className="flex flex-col gap-4">
          <h3 className="m-0">
            <button
              type="button"
              aria-expanded={moreOpen}
              aria-controls={panelId}
              onClick={() => onMoreOpenChange(!moreOpen)}
              className="flex min-h-14 w-full items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card px-4 py-3 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none"
            >
              <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-neutral-bg3 text-neutral-fg1">
                <SlidersHorizontal
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-5"
                />
              </span>
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="text-subtitle font-semibold text-neutral-fg1">
                  {t("steps.moreOptions")}
                </span>
                <span className="text-caption text-neutral-fg3">
                  {t("steps.moreOptionsHint")}
                </span>
              </span>
              {changed > 0 ? (
                <span className="shrink-0 rounded-full bg-brand-subtle px-2.5 py-0.5 text-caption font-semibold text-brand-subtle-foreground tabular-nums">
                  {t("steps.changedCount", { count: changed })}
                </span>
              ) : null}
              <ChevronDown
                aria-hidden
                strokeWidth={ICON_STROKE}
                className={cn(
                  "size-5 shrink-0 text-neutral-fg2 transition-transform duration-150 ease-jr motion-reduce:transition-none",
                  moreOpen && "rotate-180",
                )}
              />
            </button>
          </h3>
          <div id={panelId} hidden={!moreOpen} className="flex flex-col gap-4">
            {showDetails ? (
              <FormSection title={t("sections.details")} headingLevel={3}>
                {visible("facts") ? (
                  <div data-brief-field="facts">
                    <TextListField
                      namespace="studio.facts"
                      items={state.facts}
                      onChange={(facts) => patch({ facts })}
                      maxItems={BRIEF_LIMITS.facts.maxItems}
                      maxLength={BRIEF_LIMITS.facts.maxLength}
                      required={req("facts")}
                    />
                  </div>
                ) : null}
                {visible("claims") ? (
                  <div data-brief-field="claims">
                    <ClaimsField
                      claims={state.claims}
                      onChange={(claims) => patch({ claims })}
                      required={req("claims")}
                    />
                  </div>
                ) : null}
                {visible("keyMessage") ? (
                  <FieldShell
                    htmlFor="brief-key-message"
                    label={t("keyMessage.label")}
                    hint={t("keyMessage.hint")}
                    required={req("keyMessage")}
                    counter={t("counter", {
                      count: state.keyMessage.length,
                      max: BRIEF_LIMITS.keyMessage.maxLength,
                    })}
                  >
                    <Input
                      id="brief-key-message"
                      className="h-11"
                      maxLength={BRIEF_LIMITS.keyMessage.maxLength}
                      placeholder={t("keyMessage.placeholder")}
                      value={state.keyMessage}
                      onChange={(e) => patch({ keyMessage: e.target.value })}
                    />
                  </FieldShell>
                ) : null}
              </FormSection>
            ) : null}

            {showDisplay ? (
              <FormSection
                title={t("sections.display")}
                headingLevel={3}
                data-brief-field="display"
              >
                <RegulatedToggles
                  product={product}
                  showHalalMark={state.showHalalMark}
                  showRegistration={state.showRegistration}
                  useStorePhotos={state.useStorePhotos}
                  onChange={patch}
                  visible={visible}
                  findings={form.findings}
                />
              </FormSection>
            ) : null}

            {styleRefs ? (
              <FormSection
                title={t("styleRefs.title")}
                hint={t("styleRefs.hint")}
                headingLevel={3}
                data-brief-field="styleRefs"
              >
                <StyleReferences
                  brandId={styleRefs.brandId}
                  skuId={state.productSkuClusterId}
                  occasion={state.occasion}
                  channelIds={state.channels}
                  presetId={state.presetId}
                  pins={form.pins}
                  onPinsChange={form.setPins}
                  styleMemory={form.styleMemory}
                  onStyleMemoryChange={form.setStyleMemory}
                  notice={styleRefs.notice}
                />
              </FormSection>
            ) : null}

            {visible("languages") ? (
              <FormSection
                title={t("sections.languages")}
                headingLevel={3}
                data-brief-field="languages"
              >
                <Checkbox
                  className="min-h-11"
                  checked
                  disabled
                  label={`${t("languages.id")} (${t("languages.idNote")})`}
                />
                {options.languages.includes("en") ? (
                  <Checkbox
                    className="min-h-11"
                    checked={state.english}
                    label={`${t("languages.en")} (${t("languages.enNote")})`}
                    onChange={(e) => patch({ english: e.target.checked })}
                  />
                ) : null}
              </FormSection>
            ) : null}

            {showEngine && catalog ? (
              <FormSection
                title={t("sections.engine")}
                headingLevel={3}
                data-brief-field="engine"
              >
                <EnginePicker
                  catalog={catalog}
                  estimates={
                    form.estimateKey === null
                      ? null
                      : (form.currentEstimate?.estimates ?? null)
                  }
                  estimatesLoading={form.estimateLoading}
                  onChange={form.setEngine}
                />
              </FormSection>
            ) : null}
          </div>
        </div>
      ) : null}

      <PrecheckPanel
        precheck={form.shownPrecheck}
        checking={form.checking}
        error={form.precheckError}
        confirmations={state.confirmations}
        onConfirm={form.onConfirm}
        onRetry={form.retryPrecheck}
        disabled={!form.canStart}
      />

      {refusalAt === "claims" && majorsOpen.length > 0 ? (
        <MessageBar intent="warning">{t("claims.confirmNeeded")}</MessageBar>
      ) : null}

      <EstimateBar
        estimate={form.currentEstimate}
        selected={form.shownEstimate}
        loading={form.estimateLoading}
        incomplete={form.estimateIncomplete}
      />
    </div>
  );
}

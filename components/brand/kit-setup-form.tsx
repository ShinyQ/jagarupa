"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import { Stepper } from "@/components/ui/stepper";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  type BrandKitRunInput,
  KIT_BUSINESS_NAME_MAX_LENGTH,
  type KitAnswers,
  type KitSuggestions,
} from "@/lib/actions/brand/brand.types";
import { startBrandKitRun } from "@/lib/actions/brand/suggestions.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { cn } from "@/lib/utils";

import { InputPicker } from "./input-picker";
import { ProcessingDisclosure } from "./processing-disclosure";
import {
  type QuickAnswers,
  QuickQuestions,
  splitToneWords,
  toneWordsValid,
} from "./quick-questions";
import { SetupStep } from "./setup-step";
import { StartKitButton } from "./start-kit-button";
import { StickyBar } from "./sticky-bar";

/**
 * Setup screen body (US1, FR-001 to FR-006, FR-056): pre-selected inputs,
 * five pre-filled answers, cost shown as "Gratis", one tap to start.
 */
export function KitSetupForm({
  suggestions,
  firstRun,
  preferNoLogo,
}: {
  suggestions: KitSuggestions;
  firstRun: boolean;
  preferNoLogo: boolean;
}) {
  const t = useTranslations("brand.setup");
  const tp = useTranslations("brand.page");
  const te = useTranslations("errors");
  const router = useRouter();
  const initialLogo = suggestions.logoAssetId;
  const [noLogo, setNoLogo] = useState(preferNoLogo || !initialLogo);
  const [logoAssetId, setLogoAssetId] = useState<string | null>(initialLogo);
  const [productIds, setProductIds] = useState<string[]>(
    suggestions.productAssetIds.slice(0, suggestions.maxProducts),
  );
  const [businessName, setBusinessName] = useState(suggestions.businessName ?? "");
  const [answers, setAnswers] = useState<QuickAnswers>({
    category: suggestions.answers?.category ?? "",
    targetBuyer: suggestions.answers?.targetBuyer ?? "",
    toneWords: (suggestions.answers?.toneWords ?? []).join(", "),
    halal: suggestions.answers?.halal ?? "",
    registration: suggestions.answers?.registration ?? "",
    channels: suggestions.answers?.channels ?? [],
  });
  const [acknowledged, setAcknowledged] = useState(!firstRun);
  const [replaceDraft, setReplaceDraft] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);

  const blocked = suggestions.blockedReason;
  const enoughProducts = productIds.length >= suggestions.minProducts;
  const canStart =
    blocked !== "run_active" &&
    blocked !== "cap_reached" &&
    enoughProducts &&
    (noLogo || !!logoAssetId) &&
    acknowledged &&
    toneWordsValid(answers.toneWords) &&
    (!suggestions.draftExists || replaceDraft);

  function toggleProduct(assetId: string) {
    setProductIds((current) =>
      current.includes(assetId)
        ? current.filter((id) => id !== assetId)
        : current.length >= suggestions.maxProducts
          ? current
          : [...current, assetId],
    );
  }

  async function start() {
    setPending(true);
    setError(null);
    const kitAnswers: KitAnswers = {};
    if (answers.category) kitAnswers.category = answers.category;
    if (answers.targetBuyer.trim()) kitAnswers.targetBuyer = answers.targetBuyer.trim();
    const words = splitToneWords(answers.toneWords);
    if (words.length > 0) kitAnswers.toneWords = words;
    if (answers.halal) kitAnswers.halal = answers.halal;
    if (answers.registration) kitAnswers.registration = answers.registration;
    if (answers.channels.length > 0) kitAnswers.channels = answers.channels;
    const input: BrandKitRunInput = {
      logoAssetId: noLogo ? null : logoAssetId,
      noLogo,
      productAssetIds: productIds,
      ...(businessName.trim() ? { businessName: businessName.trim() } : {}),
      answers: kitAnswers,
      ...(suggestions.draftExists && replaceDraft ? { replaceDraft: true } : {}),
    };
    const result = await startBrandKitRun(input);
    if (result.ok) {
      router.push(`/app/brand/review?run=${result.data.runId}`);
      return;
    }
    setPending(false);
    if (result.error.code === "BRANDKIT_RUN_ACTIVE") {
      const runId = result.error.details?.runId;
      if (typeof runId === "string") {
        router.push(`/app/brand/review?run=${runId}`);
        return;
      }
    }
    setError(result.error);
  }

  const logoDone = noLogo || !!logoAssetId;
  const activeStep = !logoDone ? 0 : !enoughProducts ? 1 : 2;

  return (
    <div className="flex flex-col gap-4 md:gap-5">
      <Stepper
        steps={[
          { label: t("logoTitle") },
          { label: t("productsTitle") },
          { label: t("questionsTitle") },
        ]}
        activeStep={activeStep}
      />

      {blocked === "run_active" ? (
        <MessageBar
          intent="info"
          layout="multiline"
          actions={
            suggestions.activeKitRunId ? (
              <Link
                href={`/app/brand/review?run=${suggestions.activeKitRunId}`}
                className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}
              >
                {tp("openRun")}
              </Link>
            ) : undefined
          }
        >
          {t("runActive")}
        </MessageBar>
      ) : null}
      {blocked === "cap_reached" ? (
        <MessageBar intent="warning" layout="multiline">
          {t("capReached")}
        </MessageBar>
      ) : null}

      <ProcessingDisclosure
        requireAck={firstRun}
        acknowledged={acknowledged}
        onAcknowledge={() => setAcknowledged(true)}
      />

      <InputPicker
        suggestions={suggestions}
        logoAssetId={logoAssetId}
        noLogo={noLogo}
        productIds={productIds}
        onLogo={(id) => {
          setLogoAssetId(id);
          setNoLogo(false);
        }}
        onNoLogo={() => setNoLogo(true)}
        onToggleProduct={toggleProduct}
      />

      <SetupStep
        id="kit-questions-title"
        step={3}
        title={t("questionsTitle")}
        hint={t("questionsHint")}
      >
        <div className="flex flex-col gap-1">
          <label htmlFor="kit-name" className="text-body font-semibold text-neutral-fg1">
            {t("businessName")}
          </label>
          <Input
            id="kit-name"
            value={businessName}
            maxLength={KIT_BUSINESS_NAME_MAX_LENGTH}
            onChange={(e) => setBusinessName(e.target.value)}
          />
        </div>
        <QuickQuestions value={answers} onChange={setAnswers} />
      </SetupStep>

      {suggestions.draftExists ? (
        <div className="flex flex-col gap-1 rounded-lg bg-status-warning-bg p-4">
          <p className="text-caption text-status-warning-fg">{t("replaceDraftHint")}</p>
          <Checkbox
            label={t("replaceDraft")}
            checked={replaceDraft}
            onChange={(e) => setReplaceDraft(e.target.checked)}
          />
        </div>
      ) : null}

      {error ? (
        <MessageBar intent="error" layout="multiline" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}

      <StickyBar>
        <StartKitButton disabled={!canStart} pending={pending} onStart={start} />
      </StickyBar>
    </div>
  );
}

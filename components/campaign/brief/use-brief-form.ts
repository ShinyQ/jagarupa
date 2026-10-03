"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  useTransition,
} from "react";

import { useRouter } from "next/navigation";

import { useTranslations } from "next-intl";

import type { ConfirmChoice } from "@/components/rules/confirm-major-sheet";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { estimateCampaign } from "@/lib/actions/campaign/estimate.actions";
import { precheckCampaign } from "@/lib/actions/campaign/precheck.actions";
import { startCampaignRun } from "@/lib/actions/campaign/start.actions";
import {
  briefFieldErrors,
  type BriefFormState,
  buildBrief,
  estimateInputOf,
  FIELD_ERROR_KEYS,
  type FieldErrorKey,
  initialBriefState,
  precheckInputOf,
  todayInJakarta,
} from "@/lib/campaign/brief-payload";
import {
  type BriefStep,
  defaultBriefStep,
  defaultChannels,
  firstIssue,
  resolveBriefStep,
  stepIssue,
} from "@/lib/campaign/brief-steps";
import { studioRunHref } from "@/lib/nav/seller-menu";
import type {
  CampaignBrief,
  CampaignEstimate,
  CampaignOptions,
  PrecheckFinding,
  PrecheckResult,
} from "@/lib/types/campaign";
import type { EngineSelection } from "@/lib/types/images";
import type { MajorConfirmation } from "@/lib/types/rules";

import { findingKey } from "../finding-key";
import { refusalField, refusalPath } from "../refusal-field";
import type { PinnedStyleRef, StyleRefNotice } from "./style-references";

const ESTIMATE_DEBOUNCE_MS = 400;
/** Rules pre-check runs once the brief stops changing for 400 ms (008 T032). */
const PRECHECK_DEBOUNCE_MS = 400;

/** Style reference settings of the brief (011): brand, prefilled pins and the prefill notice. */
export type BriefStyleRefs = {
  brandId: string;
  initialPins: PinnedStyleRef[];
  notice: StyleRefNotice;
};

export type BriefFormProps = {
  options: CampaignOptions;
  initialBrief: CampaignBrief | null;
  fromRunId: string | null;
  canStart: boolean;
  styleRefs?: BriefStyleRefs | null;
  /** 010: approval request this brief revises (`?revisionOf=`, FR-014). */
  revisionOf?: string | null;
  /**
   * 017 B4: occasions of the upcoming planner moments, soonest first. The
   * first one is preselected on a fresh brief when the Studio offers it, and
   * the list ranks the occasion chips.
   */
  upcomingOccasions?: string[];
  /**
   * 017: product picked elsewhere (Library "Make promo", `?sku=`). Applied to a
   * fresh brief only when the Studio offers that product; the wizard then opens
   * on step 2.
   */
  initialProductSku?: string | null;
};

export type FieldErrors = Partial<Record<FieldErrorKey, string>>;

/**
 * Form state, derived values and start of the Studio brief (006 FR-001 to
 * FR-011, 008 pre-check, 011 style refs). One state shared by every wizard
 * step. `onFieldError` receives the field (and full path, for refusals) that
 * blocks the start so the wizard can route to the owning step.
 */
export function useBriefForm(
  {
    options,
    initialBrief,
    fromRunId,
    canStart,
    styleRefs = null,
    revisionOf = null,
    upcomingOccasions = [],
    initialProductSku = null,
  }: BriefFormProps,
  onFieldError?: (field: string, path: string | null) => void,
) {
  const t = useTranslations("studio");
  const router = useRouter();
  const [state, setState] = useState<BriefFormState>(() => {
    const initial = initialBriefState(options, initialBrief);
    const next = upcomingOccasions[0];
    const suggest =
      !initialBrief &&
      !!next &&
      options.fields.visible.includes("occasion") &&
      options.occasions.some((o) => o.id === next);
    const pickedSku =
      !initialBrief &&
      !!initialProductSku &&
      options.products.some((p) => p.skuClusterId === initialProductSku)
        ? initialProductSku
        : null;
    return {
      ...initial,
      ...(pickedSku ? { productSkuClusterId: pickedSku } : {}),
      ...(suggest ? { occasion: next as BriefFormState["occasion"] } : {}),
      channels: defaultChannels(initial.channels, options.channels),
    };
  });
  const [engine, setEngine] = useState<EngineSelection | null>(null);
  const [estimate, setEstimate] = useState<{
    key: string;
    value: CampaignEstimate | null;
  } | null>(null);
  const [precheck, setPrecheck] = useState<{
    key: string;
    value: PrecheckResult;
  } | null>(null);
  const [precheckError, setPrecheckError] = useState<{
    key: string;
    error: ActionErrorPayload;
  } | null>(null);
  const [precheckNonce, setPrecheckNonce] = useState(0);
  const [starting, startStarting] = useTransition();
  const [refusal, setRefusal] = useState<ActionErrorPayload | null>(null);
  const [showErrors, setShowErrors] = useState(false);
  const [pins, setPins] = useState<PinnedStyleRef[]>(() =>
    styleRefs && styleRefs.initialPins.length > 0
      ? styleRefs.initialPins
      : (initialBrief?.styleReferenceAssetIds ?? []).map((assetId) => ({
          assetId,
          campaignId: "",
          url: "",
        })),
  );
  const [styleMemory, setStyleMemory] = useState(
    initialBrief?.styleMemory ?? true,
  );

  const visibleSet = useMemo(
    () => new Set(options.fields.visible),
    [options.fields.visible],
  );
  const requiredSet = useMemo(
    () => new Set(options.fields.required),
    [options.fields.required],
  );
  const visible = useCallback(
    (field: string) => visibleSet.has(field),
    [visibleSet],
  );
  const req = useCallback(
    (field: string) => requiredSet.has(field),
    [requiredSet],
  );
  const product =
    options.products.find(
      (p) => p.skuClusterId === state.productSkuClusterId,
    ) ?? null;

  const brief = buildBrief(
    state,
    options,
    engine,
    fromRunId,
    styleRefs ? { pins, styleMemory } : null,
    revisionOf,
  );
  const estimateKey =
    state.channels.length > 0 && state.productSkuClusterId
      ? JSON.stringify(estimateInputOf(brief))
      : null;
  const estimateLoading = estimateKey !== null && estimate?.key !== estimateKey;
  const currentEstimate =
    estimateKey !== null && estimate?.key === estimateKey
      ? estimate.value
      : null;
  useEffect(() => {
    if (estimateKey === null) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      const result = await estimateCampaign(JSON.parse(estimateKey));
      if (cancelled) return;
      setEstimate({ key: estimateKey, value: result.ok ? result.data : null });
    }, ESTIMATE_DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [estimateKey]);

  function patch(next: Partial<BriefFormState>) {
    setState((s) => ({ ...s, ...next }));
    setRefusal(null);
  }

  const errorCodes = briefFieldErrors(state, todayInJakarta());
  const fieldErrors: FieldErrors = {};
  for (const key of FIELD_ERROR_KEYS) {
    const code = errorCodes[key];
    if (code) fieldErrors[key] = t(`promo.errors.${code}`);
  }
  const hasFieldErrors = Object.keys(fieldErrors).length > 0;
  const shownErrors: FieldErrors = showErrors ? { ...fieldErrors } : {};
  // Errors are shown once the value is complete or after a start attempt.
  for (const key of ["promoPrice", "endDate", "percent"] as const) {
    if (fieldErrors[key]) shownErrors[key] = fieldErrors[key];
  }

  // Invalid promo values are refused by the brief sanitizer; the form shows them first.
  const precheckable = state.channels.length > 0 && !hasFieldErrors;
  const precheckKey = JSON.stringify(precheckInputOf(brief));
  const currentPrecheck =
    precheck && precheck.key === precheckKey ? precheck.value : null;
  const currentPrecheckError =
    precheckError && precheckError.key === precheckKey
      ? precheckError.error
      : null;
  const checking = precheckable && !currentPrecheck && !currentPrecheckError;

  useEffect(() => {
    if (!precheckable) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      const result = await precheckCampaign(JSON.parse(precheckKey));
      if (cancelled) return;
      if (result.ok) setPrecheck({ key: precheckKey, value: result.data });
      else setPrecheckError({ key: precheckKey, error: result.error });
    }, PRECHECK_DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [precheckKey, precheckable, precheckNonce]);

  const findings: PrecheckFinding[] = currentPrecheck?.findings ?? [];
  const blockers = findings.filter((f) => f.severity === "BLOCKER");
  const majorsOpen = findings.filter(
    (f) => f.severity === "MAJOR" && !state.confirmations[findingKey(f)],
  );

  const selectedEstimate =
    currentEstimate && engine?.imageEngine
      ? (currentEstimate.estimates.find(
          (e) => e.engineId === engine.imageEngine,
        ) ?? null)
      : null;
  const skipsGeneration = currentEstimate?.skipsGeneration ?? false;
  const engineReady = skipsGeneration
    ? currentEstimate !== null
    : !!engine?.canStart && selectedEstimate !== null;
  const startEnabled =
    canStart &&
    !!state.productSkuClusterId &&
    state.channels.length > 0 &&
    engineReady &&
    blockers.length === 0 &&
    majorsOpen.length === 0;
  /** Estimate shown next to Start (the first one when the brief skips generation). */
  const shownEstimate = skipsGeneration
    ? (currentEstimate?.estimates[0] ?? null)
    : selectedEstimate;
  const estimateIncomplete = estimateKey === null;
  const estimateReady =
    !estimateLoading &&
    !estimateIncomplete &&
    currentEstimate !== null &&
    shownEstimate !== null;

  async function runPrecheck(): Promise<PrecheckResult | null> {
    const key = precheckKey;
    const result = await precheckCampaign(JSON.parse(key));
    if (result.ok) {
      setPrecheck({ key, value: result.data });
      return result.data;
    }
    setPrecheckError({ key, error: result.error });
    return null;
  }

  function retryPrecheck() {
    setPrecheckError(null);
    setPrecheckNonce((n) => n + 1);
  }

  function onConfirm(confirmed: PrecheckFinding[], choice: ConfirmChoice) {
    setState((s) => {
      const next = { ...s.confirmations };
      for (const finding of confirmed) {
        next[findingKey(finding)] = {
          ruleId: finding.ruleId,
          findingFingerprint: finding.fingerprint ?? "",
          reasonId: choice.reasonId,
          ...(choice.reasonText ? { reasonText: choice.reasonText } : {}),
        };
      }
      return { ...s, confirmations: next };
    });
    setRefusal(null);
  }

  /** Confirmations for the MAJOR findings of a pre-check result (brief fields of FR-051). */
  function confirmationFields(result: PrecheckResult | null) {
    const majors = (result?.findings ?? []).filter(
      (f) => f.severity === "MAJOR",
    );
    const entries = majors
      .map((f) => state.confirmations[findingKey(f)])
      .filter((e): e is MajorConfirmation => !!e);
    const majorConfirmations = entries.filter((e) => e.findingFingerprint);
    const ruleIds = [...new Set(entries.map((e) => e.ruleId))];
    return {
      ...(majorConfirmations.length ? { majorConfirmations } : {}),
      ...(ruleIds.length ? { confirmedMajorRuleIds: ruleIds } : {}),
    };
  }

  /** Field blocking `step`, or null; shows the field errors when there is one. */
  function validateStep(step: BriefStep): string | null {
    const field = stepIssue(step, state, errorCodes);
    if (field) setShowErrors(true);
    return field;
  }

  function onStart() {
    setShowErrors(true);
    setRefusal(null);
    const issue = firstIssue(state, errorCodes);
    if (issue) {
      onFieldError?.(issue.field, null);
      return;
    }
    if (hasFieldErrors || !state.productSkuClusterId) return;
    startStarting(async () => {
      let checked = currentPrecheck;
      if (!checked) {
        checked = await runPrecheck();
        const open = (checked?.findings ?? []).some(
          (f) =>
            f.severity === "BLOCKER" ||
            (f.severity === "MAJOR" && !state.confirmations[findingKey(f)]),
        );
        if (open) return;
      }
      const result = await startCampaignRun({
        kind: "campaign",
        input: {
          ...brief,
          ...confirmationFields(checked),
          productSkuClusterId: state.productSkuClusterId as string,
        },
      });
      if (result.ok) {
        router.push(studioRunHref(result.data.runId));
        return;
      }
      setRefusal(result.error);
      const details = result.error.details;
      if (result.error.code === "STYLE_REF_NOT_ELIGIBLE") {
        const gone =
          typeof details?.assetId === "string" ? details.assetId : null;
        setPins((current) =>
          gone ? current.filter((p) => p.assetId !== gone) : [],
        );
      }
      if (
        result.error.code === "CLAIM_BLOCKED" &&
        Array.isArray(details?.findings)
      ) {
        setPrecheck({
          key: precheckKey,
          value: {
            findings: (details.findings as PrecheckFinding[]).map((f) => ({
              ...f,
              severity: f.severity ?? "BLOCKER",
            })),
            canStart: false,
            confirmRequired: [],
          },
        });
      }
      // Evidence changed or a confirmation is missing: check again for the current findings.
      if (
        result.error.code === "CLAIM_CONFIRMATION_REQUIRED" ||
        result.error.code === "FINDING_NOT_OPEN"
      ) {
        setPrecheck(null);
        setPrecheckError(null);
        setPrecheckNonce((n) => n + 1);
      }
      const field = refusalField(result.error);
      if (field) onFieldError?.(field, refusalPath(result.error));
    });
  }

  /** Step a prefilled brief opens on (restore, revision or style reference). */
  const productPicked =
    !!initialProductSku && state.productSkuClusterId === initialProductSku;
  const prefilled =
    initialBrief !== null ||
    (styleRefs?.initialPins.length ?? 0) > 0 ||
    productPicked;
  const restoredOrPinned =
    initialBrief !== null || (styleRefs?.initialPins.length ?? 0) > 0;
  // A product picked elsewhere still needs the promo choices: open on step 2.
  const initialStep =
    productPicked && !restoredOrPinned
      ? (Math.min(2, defaultBriefStep(true, state, errorCodes)) as BriefStep)
      : defaultBriefStep(prefilled, state, errorCodes);

  return {
    options,
    upcomingOccasions,
    canStart,
    styleRefs,
    state,
    patch,
    visible,
    req,
    product,
    // Engine and estimate
    engine,
    setEngine,
    estimateKey,
    estimateLoading,
    estimateIncomplete,
    estimateReady,
    currentEstimate,
    shownEstimate,
    skipsGeneration,
    // Validation
    fieldErrors,
    shownErrors,
    hasFieldErrors,
    showErrors,
    validateStep,
    initialStep,
    stepIssue: (step: BriefStep) => stepIssue(step, state, errorCodes),
    resolveStep: (requested: BriefStep) =>
      resolveBriefStep(requested, state, errorCodes),
    // Pre-check
    currentPrecheck,
    shownPrecheck:
      currentPrecheck ?? (checking ? (precheck?.value ?? null) : null),
    checking,
    precheckError: currentPrecheckError,
    retryPrecheck,
    onConfirm,
    findings,
    majorsOpen,
    // Style references
    pins,
    setPins: (next: PinnedStyleRef[]) => {
      setPins(next);
      setRefusal(null);
    },
    styleMemory,
    setStyleMemory,
    // Start
    startEnabled,
    starting,
    onStart,
    refusal,
    dismissRefusal: () => setRefusal(null),
  };
}

export type BriefForm = ReturnType<typeof useBriefForm>;

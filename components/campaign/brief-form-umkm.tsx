"use client";

import { useCallback, useEffect, useMemo, useRef, useState, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { EnginePicker } from "@/components/images/engine-picker";
import { PlaybookAskProvider } from "@/components/rules/playbook-ask-provider";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { estimateCampaign } from "@/lib/actions/campaign/estimate.actions";
import { precheckCampaign } from "@/lib/actions/campaign/precheck.actions";
import { startCampaignRun } from "@/lib/actions/campaign/start.actions";
import { studioRunHref } from "@/lib/nav/seller-menu";
import {
  BRIEF_LIMITS,
  type BriefLanguage,
  type CampaignBrief,
  type CampaignEstimate,
  type CampaignGoal,
  type CampaignOccasion,
  type CampaignOptions,
  type PrecheckFinding,
  type PrecheckResult,
  type Promo,
  type PromoType,
  type RegistrationDisplay,
} from "@/lib/types/campaign";
import type { EngineSelection, ImageEngineList } from "@/lib/types/images";
import type {
  FieldConfirmation,
  TouchedField,
  VoiceBrief,
  VoiceFieldName,
  VoiceOptions,
} from "@/lib/types/voice";
import type { MajorConfirmation } from "@/lib/types/rules";
import type { ConfirmChoice } from "@/components/rules/confirm-major-sheet";

import {
  type PinnedStyleRef,
  type StyleRefNotice,
  StyleReferences,
} from "./brief/style-references";
import { ChannelPicker } from "./channel-picker";
import { ClaimsField } from "./claims-field";
import { ChoiceChips, FieldShell, FormSection } from "./form-bits";
import { findingKey, PrecheckPanel } from "./precheck-panel";
import { PresetPicker } from "./preset-picker";
import { ProductPicker } from "./product-picker";
import { RefusalBanner, refusalField } from "./refusal-banner";
import { RegulatedToggles } from "./regulated-toggles";
import { EstimateBar } from "./estimate-bar";
import { TextListField } from "./text-list-field";
import { useCampaignText } from "./use-campaign-text";

// 015: the voice panel is loaded after first paint to keep the Studio in its bundle budget.
const VoiceBriefPanel = dynamic(
  () => import("./voice/voice-brief-panel").then((m) => m.VoiceBriefPanel),
  { ssr: false },
);

const ESTIMATE_DEBOUNCE_MS = 400;
/** Rules pre-check runs once the brief stops changing for 400 ms (008 T032). */
const PRECHECK_DEBOUNCE_MS = 400;
const RUPIAH_PATTERN = /^\d{1,10}$/;

/** Promo fields shown per promo type (mirrors services/api/config/brief_catalog.yaml). */
const PROMO_FIELDS: Record<PromoType, Array<keyof Promo>> = {
  none: [],
  percent_discount: ["percent", "startDate", "endDate"],
  price_cut: ["normalPriceIdr", "promoPriceIdr", "startDate", "endDate"],
  free_shipping: ["startDate", "endDate"],
  bundle: ["promoPriceIdr", "startDate", "endDate"],
};

type FormState = {
  productSkuClusterId: string | null;
  goal: CampaignGoal;
  occasion: CampaignOccasion;
  promoType: PromoType;
  percent: string;
  normalPrice: string;
  promoPrice: string;
  startDate: string;
  endDate: string;
  headline: string;
  price: string;
  channels: string[];
  facts: string[];
  claims: string[];
  showHalalMark: boolean;
  showRegistration: RegistrationDisplay;
  useStorePhotos: boolean;
  presetId: string;
  english: boolean;
  keyMessage: string;
  /** MAJOR confirmations with a reason, by finding fingerprint (008 FR-047). */
  confirmations: Record<string, MajorConfirmation>;
};

/** Form keys behind each voice brief field (015 FR-032, FR-034). */
const VOICE_FORM_KEYS: Record<VoiceFieldName, Array<keyof FormState>> = {
  product: ["productSkuClusterId"],
  goal: ["goal"],
  occasion: ["occasion"],
  occasionLabel: [],
  promoType: ["promoType"],
  percent: ["percent"],
  normalPriceIdr: ["normalPrice", "price"],
  promoPriceIdr: ["promoPrice"],
  startDate: ["startDate"],
  endDate: ["endDate"],
  promoHeadline: ["headline"],
  keyMessage: ["keyMessage"],
  channels: ["channels"],
  facts: ["facts"],
  claims: ["claims"],
  useStorePhotos: ["useStorePhotos"],
  languages: ["english"],
  showHalalMark: ["showHalalMark"],
  showRegistration: ["showRegistration"],
  presetId: ["presetId"],
  imageEngine: [],
};

function formValueText(value: unknown): string {
  if (Array.isArray(value)) return value.join(", ").slice(0, 200);
  return String(value ?? "").slice(0, 200);
}

/** Form values from a voice mapping; `force` applies even to fields the seller typed. */
function voiceValues(
  brief: Partial<CampaignBrief>,
  options: CampaignOptions,
  current: FormState,
): Partial<FormState> {
  const out: Partial<FormState> = {};
  if (brief.productSkuClusterId && options.products.some((p) => p.skuClusterId === brief.productSkuClusterId)) {
    out.productSkuClusterId = brief.productSkuClusterId;
  }
  if (brief.goal) out.goal = brief.goal;
  if (brief.occasion && options.occasions.some((o) => o.id === brief.occasion)) out.occasion = brief.occasion;
  const promo = brief.promo;
  if (promo) {
    out.promoType = promo.type;
    if (promo.percent !== undefined) out.percent = String(promo.percent);
    if (promo.normalPriceIdr !== undefined) out.normalPrice = String(promo.normalPriceIdr);
    if (promo.promoPriceIdr !== undefined) out.promoPrice = String(promo.promoPriceIdr);
    if (promo.startDate) out.startDate = promo.startDate;
    if (promo.endDate) out.endDate = promo.endDate;
    if (promo.headline) out.headline = promo.headline;
  }
  if (brief.priceIdr !== undefined) out.price = String(brief.priceIdr);
  const channelIds = new Set(options.channels.map((c) => c.id));
  if (brief.channels?.length) out.channels = brief.channels.filter((id) => channelIds.has(id));
  if (brief.facts?.length) out.facts = brief.facts;
  if (brief.claims?.length) out.claims = brief.claims;
  if (brief.keyMessage) out.keyMessage = brief.keyMessage;
  if (brief.useStorePhotos !== undefined) out.useStorePhotos = brief.useStorePhotos;
  if (brief.languages) out.english = brief.languages.includes("en");
  const product = options.products.find(
    (p) => p.skuClusterId === (out.productSkuClusterId ?? current.productSkuClusterId),
  );
  if (brief.showHalalMark !== undefined) out.showHalalMark = !!product?.halalDisplayAllowed && brief.showHalalMark;
  if (brief.showRegistration && (brief.showRegistration === "none" || product?.registrations.includes(brief.showRegistration as never))) {
    out.showRegistration = brief.showRegistration;
  }
  if (brief.presetId && (brief.presetId === "auto" || options.presets.some((p) => p.presetId === brief.presetId))) {
    out.presetId = brief.presetId;
  }
  return out;
}

type FieldErrors = Partial<Record<"percent" | "normalPrice" | "promoPrice" | "startDate" | "endDate" | "price", string>>;

function todayInJakarta(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Jakarta",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function numberText(value: number | undefined): string {
  return typeof value === "number" ? String(value) : "";
}

function initialState(options: CampaignOptions, brief: CampaignBrief | null): FormState {
  const defaultPreset = options.presets.find((p) => p.isDefault)?.presetId ?? "auto";
  const firstReady =
    options.products.find((p) => p.cutoutReady)?.skuClusterId ??
    options.products[0]?.skuClusterId ??
    null;
  const knownProduct =
    brief && options.products.some((p) => p.skuClusterId === brief.productSkuClusterId)
      ? brief.productSkuClusterId
      : null;
  const channelIds = new Set(options.channels.map((c) => c.id));
  return {
    productSkuClusterId: knownProduct ?? firstReady,
    goal: brief?.goal ?? "promo",
    occasion: brief?.occasion ?? "none",
    promoType: brief?.promo?.type ?? "none",
    percent: numberText(brief?.promo?.percent),
    normalPrice: numberText(brief?.promo?.normalPriceIdr),
    promoPrice: numberText(brief?.promo?.promoPriceIdr),
    startDate: brief?.promo?.startDate ?? "",
    endDate: brief?.promo?.endDate ?? "",
    headline: brief?.promo?.headline ?? "",
    price: numberText(brief?.priceIdr),
    channels: (brief?.channels ?? []).filter((id) => channelIds.has(id)),
    facts: brief?.facts ?? [],
    claims: brief?.claims ?? [],
    showHalalMark: brief?.showHalalMark ?? false,
    showRegistration: brief?.showRegistration ?? "none",
    useStorePhotos: brief?.useStorePhotos ?? false,
    presetId:
      brief?.presetId &&
      (brief.presetId === "auto" || options.presets.some((p) => p.presetId === brief.presetId))
        ? brief.presetId
        : defaultPreset,
    english: brief?.languages.includes("en") ?? false,
    keyMessage: brief?.keyMessage ?? "",
    confirmations: {},
  };
}

function toInt(text: string): number | undefined {
  return RUPIAH_PATTERN.test(text.trim()) ? Number(text.trim()) : undefined;
}

/** Brief built from the form; `partial` omits a missing product (estimate and pre-check). */
function buildBrief(
  state: FormState,
  options: CampaignOptions,
  engine: EngineSelection | null,
  fromRunId: string | null,
  style: { pins: PinnedStyleRef[]; styleMemory: boolean } | null,
  voiceBriefId: string | null = null,
  revisionOf: string | null = null,
): Omit<CampaignBrief, "productSkuClusterId"> & { productSkuClusterId?: string } {
  const languages: BriefLanguage[] = state.english && options.languages.includes("en") ? ["id", "en"] : ["id"];
  const promoFields = PROMO_FIELDS[state.promoType];
  const promo: Promo = { type: state.promoType };
  if (promoFields.includes("percent")) promo.percent = toInt(state.percent);
  if (promoFields.includes("normalPriceIdr")) promo.normalPriceIdr = toInt(state.normalPrice);
  if (promoFields.includes("promoPriceIdr")) promo.promoPriceIdr = toInt(state.promoPrice);
  if (promoFields.includes("startDate") && state.startDate) promo.startDate = state.startDate;
  if (promoFields.includes("endDate") && state.endDate) promo.endDate = state.endDate;
  if (state.promoType !== "none" && state.headline.trim()) promo.headline = state.headline.trim();
  for (const key of Object.keys(promo) as Array<keyof Promo>) {
    if (promo[key] === undefined) delete promo[key];
  }
  const product = options.products.find((p) => p.skuClusterId === state.productSkuClusterId);
  const facts = state.facts.map((f) => f.trim()).filter(Boolean);
  const claims = state.claims.map((c) => c.trim()).filter(Boolean);
  return {
    schemaVersion: 1,
    ...(state.productSkuClusterId ? { productSkuClusterId: state.productSkuClusterId } : {}),
    goal: state.goal,
    occasion: state.occasion,
    promo,
    ...(toInt(state.price) !== undefined ? { priceIdr: toInt(state.price) } : {}),
    channels: state.channels,
    ...(facts.length ? { facts } : {}),
    ...(claims.length ? { claims } : {}),
    showHalalMark: !!product?.halalDisplayAllowed && state.showHalalMark,
    showRegistration:
      product && product.registrations.includes(state.showRegistration as never)
        ? state.showRegistration
        : "none",
    useStorePhotos: state.useStorePhotos,
    presetId: state.presetId,
    languages,
    ...(state.keyMessage.trim() ? { keyMessage: state.keyMessage.trim() } : {}),
    ...(engine?.imageEngine ? { imageEngine: engine.imageEngine, allowFallback: engine.allowFallback } : {}),
    ...(fromRunId ? { fromRunId } : {}),
    ...(style && style.pins.length > 0
      ? { styleReferenceAssetIds: style.pins.map((p) => p.assetId) }
      : {}),
    ...(style ? { styleMemory: style.styleMemory } : {}),
    ...(voiceBriefId ? { voiceBriefId } : {}),
    ...(revisionOf ? { revisionOf } : {}),
  };
}

/** Style reference settings of the brief (011): brand, prefilled pins and the prefill notice. */
export type BriefStyleRefs = {
  brandId: string;
  initialPins: PinnedStyleRef[];
  notice: StyleRefNotice;
};

/**
 * UMKM Studio brief (FR-001 to FR-011, T038, T044): structured fields only,
 * no free prompt; the estimate is refreshed while the form changes and Start
 * stays disabled without one.
 */
export function BriefFormUmkm({
  options,
  catalog,
  thumbs,
  initialBrief,
  fromRunId,
  canStart,
  styleRefs = null,
  voiceOptions = null,
  voiceDraft = null,
  revisionOf = null,
}: {
  options: CampaignOptions;
  catalog: ImageEngineList | null;
  thumbs: Record<string, string | null>;
  initialBrief: CampaignBrief | null;
  fromRunId: string | null;
  canStart: boolean;
  styleRefs?: BriefStyleRefs | null;
  voiceOptions?: VoiceOptions | null;
  voiceDraft?: VoiceBrief | null;
  /** 010: approval request this brief revises (`?revisionOf=`, FR-014). */
  revisionOf?: string | null;
}) {
  const t = useTranslations("studio");
  const tVoice = useTranslations("voice");
  const uiLocale = useLocale() === "en" ? "en" : "id";
  const [voiceState, setVoiceState] = useState<VoiceBrief | null>(null);
  const voiceConfirmRef = useRef<((items: FieldConfirmation[]) => Promise<void>) | null>(null);
  const voice = {
    draft: voiceState,
    confirm: (items: FieldConfirmation[]) => voiceConfirmRef.current?.(items) ?? Promise.resolve(),
  };
  const [touched, setTouched] = useState<Set<keyof FormState>>(() => new Set());
  const [autoCheck, setAutoCheck] = useState(0);
  const formRef = useRef<HTMLFormElement>(null);
  const { labelFor } = useCampaignText();
  const router = useRouter();
  const [state, setState] = useState<FormState>(() => initialState(options, initialBrief));
  const [engine, setEngine] = useState<EngineSelection | null>(null);
  const [estimate, setEstimate] = useState<{ key: string; value: CampaignEstimate | null } | null>(null);
  const [precheck, setPrecheck] = useState<{ key: string; value: PrecheckResult } | null>(null);
  const [precheckError, setPrecheckError] = useState<{ key: string; error: ActionErrorPayload } | null>(null);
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
  const [styleMemory, setStyleMemory] = useState(initialBrief?.styleMemory ?? true);

  const visibleSet = useMemo(() => new Set(options.fields.visible), [options.fields.visible]);
  const requiredSet = useMemo(() => new Set(options.fields.required), [options.fields.required]);
  const visible = useCallback((field: string) => visibleSet.has(field), [visibleSet]);
  const product = options.products.find((p) => p.skuClusterId === state.productSkuClusterId) ?? null;

  const voiceMapping =
    voice.draft && (voice.draft.status === "mapped" || voice.draft.status === "confirmed")
      ? voice.draft.mapping
      : undefined;
  const voiceBriefId = voiceMapping && voice.draft ? voice.draft.voiceBriefId : null;
  const openHighlights = voiceMapping?.openHighlights ?? 0;
  const brief = buildBrief(
    state,
    options,
    engine,
    fromRunId,
    styleRefs ? { pins, styleMemory } : null,
    voiceBriefId,
    revisionOf,
  );
  const estimateInput = {
    ...brief,
    facts: undefined,
    claims: undefined,
    keyMessage: undefined,
    promo: undefined,
    fromRunId: undefined,
    styleReferenceAssetIds: undefined,
    styleMemory: undefined,
    voiceBriefId: undefined,
    revisionOf: undefined,
  };
  const estimateKey =
    state.channels.length > 0 && state.productSkuClusterId ? JSON.stringify(estimateInput) : null;
  const estimateLoading = estimateKey !== null && estimate?.key !== estimateKey;
  const currentEstimate = estimateKey !== null && estimate?.key === estimateKey ? estimate.value : null;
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

  /** Seller edits: mark the fields typed and record edits of highlighted voice fields. */
  function patch(next: Partial<FormState>) {
    setState((s) => ({ ...s, ...next }));
    setRefusal(null);
    const keys = Object.keys(next) as Array<keyof FormState>;
    setTouched((prev) => new Set([...prev, ...keys]));
    if (voiceMapping) {
      const edited = voiceMapping.fieldStates
        .filter((f) => f.highlight && f.confirmed !== "edited")
        .filter((f) => VOICE_FORM_KEYS[f.field].some((k) => keys.includes(k)))
        .map((f) => ({ field: f.field, action: "edited" as const }));
      if (edited.length) void voice.confirm(edited);
    }
  }

  function touchedFields(): TouchedField[] {
    const out: TouchedField[] = [];
    for (const [field, keys] of Object.entries(VOICE_FORM_KEYS) as Array<[VoiceFieldName, Array<keyof FormState>]>) {
      const key = keys.find((k) => touched.has(k));
      if (key) out.push({ field, value: formValueText(state[key]) });
    }
    return out;
  }

  function onVoiceMapped(mapped: VoiceBrief) {
    const proposed = mapped.mapping?.proposedBrief;
    if (!proposed) return;
    setState((s) => {
      const values = voiceValues(proposed, options, s);
      const next = { ...s };
      for (const [key, value] of Object.entries(values) as Array<[keyof FormState, never]>) {
        if (!touched.has(key)) {
          next[key] = value;
        } else if (Array.isArray(s[key]) && Array.isArray(value)) {
          // FR-032: list items from voice are added, typed items are never removed.
          const limit = key === "claims" ? BRIEF_LIMITS.claims.maxItems : key === "facts" ? BRIEF_LIMITS.facts.maxItems : 8;
          next[key] = [...new Set([...(s[key] as string[]), ...(value as string[])])].slice(0, limit) as never;
        }
      }
      return next;
    });
    setRefusal(null);
    setAutoCheck((n) => n + 1);
  }

  function onVoiceSuggestion(field: VoiceFieldName) {
    const proposed = voiceMapping?.proposedBrief;
    if (!proposed) return;
    const values = voiceValues(proposed, options, state);
    const next: Partial<FormState> = {};
    for (const key of VOICE_FORM_KEYS[field]) {
      if (values[key] !== undefined) (next as Record<string, unknown>)[key] = values[key];
    }
    setState((s) => ({ ...s, ...next }));
    void voice.confirm([{ field, action: "edited" }]);
  }

  function onVoiceProduct(sku: string) {
    setState((s) => ({ ...s, productSkuClusterId: sku, showHalalMark: false, showRegistration: "none" }));
    void voice.confirm([{ field: "product", action: "edited" }]);
  }

  function focusForm() {
    const first = formRef.current?.querySelector<HTMLElement>("input, button[role='radio'], select, textarea");
    formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    first?.focus({ preventScroll: true });
  }

  const fieldErrors: FieldErrors = {};
  {
    const promoFields = PROMO_FIELDS[state.promoType];
    const whole = t("promo.errors.wholeRupiah");
    if (promoFields.includes("percent") && state.percent) {
      const n = toInt(state.percent);
      if (n === undefined || n < BRIEF_LIMITS.promoPercent.min || n > BRIEF_LIMITS.promoPercent.max) {
        fieldErrors.percent = t("promo.errors.percentRange");
      }
    }
    if (promoFields.includes("normalPriceIdr") && state.normalPrice && toInt(state.normalPrice) === undefined) {
      fieldErrors.normalPrice = whole;
    }
    if (promoFields.includes("promoPriceIdr") && state.promoPrice && toInt(state.promoPrice) === undefined) {
      fieldErrors.promoPrice = whole;
    }
    const normal = toInt(state.normalPrice);
    const promoPrice = toInt(state.promoPrice);
    if (
      promoFields.includes("normalPriceIdr") &&
      normal !== undefined &&
      promoPrice !== undefined &&
      promoPrice >= normal
    ) {
      fieldErrors.promoPrice = t("promo.errors.promoPriceNotLower");
    }
    if (state.price && toInt(state.price) === undefined) fieldErrors.price = whole;
    if (promoFields.includes("endDate") && state.startDate && state.endDate && state.endDate < state.startDate) {
      fieldErrors.endDate = t("promo.errors.endBeforeStart");
    }
    const today = todayInJakarta();
    if (promoFields.includes("endDate") && state.endDate && state.endDate < today) {
      fieldErrors.endDate = fieldErrors.endDate ?? t("promo.errors.inPast");
    }
    if (promoFields.includes("startDate") && state.startDate && state.startDate < today && !state.endDate) {
      fieldErrors.startDate = t("promo.errors.inPast");
    }
  }
  const hasFieldErrors = Object.keys(fieldErrors).length > 0;
  const shownErrors: FieldErrors = showErrors ? fieldErrors : {};
  // Errors are shown once the value is complete or after a start attempt.
  for (const key of ["promoPrice", "endDate", "percent"] as const) {
    if (fieldErrors[key]) shownErrors[key] = fieldErrors[key];
  }

  // Invalid promo values are refused by the brief sanitizer; the form shows them first.
  const precheckable = state.channels.length > 0 && !hasFieldErrors;
  const precheckKey = JSON.stringify({
    ...brief,
    imageEngine: undefined,
    allowFallback: undefined,
    fromRunId: undefined,
    presetId: undefined,
  });
  const currentPrecheck = precheck && precheck.key === precheckKey ? precheck.value : null;
  const currentPrecheckError = precheckError && precheckError.key === precheckKey ? precheckError.error : null;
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
  const majorsOpen = findings.filter((f) => f.severity === "MAJOR" && !state.confirmations[findingKey(f)]);

  const selectedEstimate =
    currentEstimate && engine?.imageEngine
      ? (currentEstimate.estimates.find((e) => e.engineId === engine.imageEngine) ?? null)
      : null;
  const skipsGeneration = currentEstimate?.skipsGeneration ?? false;
  const engineReady = skipsGeneration ? currentEstimate !== null : !!engine?.canStart && selectedEstimate !== null;
  const startEnabled =
    canStart &&
    !!state.productSkuClusterId &&
    state.channels.length > 0 &&
    engineReady &&
    blockers.length === 0 &&
    majorsOpen.length === 0 &&
    openHighlights === 0;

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

  useEffect(() => {
    // 015 FR-033: run the pre-check after a voice mapping filled the form.
    if (autoCheck > 0) setPrecheckNonce((n) => n + 1);
  }, [autoCheck]);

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
    const majors = (result?.findings ?? []).filter((f) => f.severity === "MAJOR");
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

  function onStart() {
    setShowErrors(true);
    setRefusal(null);
    if (hasFieldErrors || !state.productSkuClusterId) return;
    startStarting(async () => {
      let checked = currentPrecheck;
      if (!checked) {
        checked = await runPrecheck();
        const open = (checked?.findings ?? []).some(
          (f) => f.severity === "BLOCKER" || (f.severity === "MAJOR" && !state.confirmations[findingKey(f)]),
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
        const gone = typeof details?.assetId === "string" ? details.assetId : null;
        setPins((current) => (gone ? current.filter((p) => p.assetId !== gone) : []));
      }
      if (result.error.code === "CLAIM_BLOCKED" && Array.isArray(details?.findings)) {
        setPrecheck({
          key: precheckKey,
          value: {
            findings: (details.findings as PrecheckFinding[]).map((f) => ({ ...f, severity: f.severity ?? "BLOCKER" })),
            canStart: false,
            confirmRequired: [],
          },
        });
      }
      // Evidence changed or a confirmation is missing: check again for the current findings.
      if (result.error.code === "CLAIM_CONFIRMATION_REQUIRED" || result.error.code === "FINDING_NOT_OPEN") {
        setPrecheck(null);
        setPrecheckError(null);
        setPrecheckNonce((n) => n + 1);
      }
    });
  }

  const refusalAt = refusal ? refusalField(refusal) : null;
  const promoFields = PROMO_FIELDS[state.promoType];
  const req = (field: string) => requiredSet.has(field);
  const choices = (items: { id: string; labelKey: string }[]) =>
    items.map((item) => ({ value: item.id, label: labelFor(item.labelKey, item.id) }));

  return (
    <PlaybookAskProvider>
    <div className="flex flex-col gap-4">
    <VoiceBriefPanel
      initialOptions={voiceOptions}
      initialDraft={voiceDraft}
      uiLocale={uiLocale}
      getTouched={touchedFields}
      onMapped={onVoiceMapped}
      onDraftChange={setVoiceState}
      bindConfirm={(fn) => (voiceConfirmRef.current = fn)}
      onApplySuggestion={onVoiceSuggestion}
      onChooseProduct={onVoiceProduct}
      onTypeInstead={focusForm}
    />
      <form
        ref={formRef}
        className="flex flex-col gap-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          if (startEnabled) onStart();
        }}
      >
        <p className="text-caption text-neutral-fg3">{t("noPromptNote")}</p>
        {!canStart ? <MessageBar intent="warning">{t("noPermission")}</MessageBar> : null}

        {visible("productSkuClusterId") ? (
          <FormSection title={t("sections.product")} hint={t("product.hint")}>
            <ProductPicker
              products={options.products}
              thumbs={thumbs}
              value={state.productSkuClusterId}
              onChange={(id) => patch({ productSkuClusterId: id, showHalalMark: false, showRegistration: "none" })}
            />
          </FormSection>
        ) : null}

        <FormSection title={t("sections.goal")}>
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
            <FieldShell label={t("goal.occasionLabel")} hint={t("goal.occasionHint")} required={req("occasion")}>
              <ChoiceChips
                name="occasion"
                label={t("goal.occasionLabel")}
                choices={choices(options.occasions)}
                value={state.occasion}
                onChange={(value) => patch({ occasion: value as CampaignOccasion })}
              />
            </FieldShell>
          ) : null}
        </FormSection>

        {visible("promo") || visible("priceIdr") ? (
          <FormSection title={t("sections.promo")} hint={t("promo.priceHint")}>
            {visible("priceIdr") ? (
              <FieldShell htmlFor="brief-price" label={t("promo.price")} required={req("priceIdr")} error={shownErrors.price}>
                <Input
                  id="brief-price"
                  inputMode="numeric"
                  autoComplete="off"
                  className="h-11"
                  value={state.price}
                  aria-invalid={!!shownErrors.price}
                  onChange={(e) => patch({ price: e.target.value.replace(/[^\d]/g, "") })}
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
                    <FieldShell htmlFor="brief-percent" label={t("promo.percent")} required error={shownErrors.percent}>
                      <Input
                        id="brief-percent"
                        inputMode="numeric"
                        className="h-11"
                        value={state.percent}
                        aria-invalid={!!shownErrors.percent}
                        onChange={(e) => patch({ percent: e.target.value.replace(/[^\d]/g, "").slice(0, 2) })}
                      />
                    </FieldShell>
                  ) : null}
                  {promoFields.includes("normalPriceIdr") ? (
                    <FieldShell htmlFor="brief-normal" label={t("promo.normalPrice")} required error={shownErrors.normalPrice}>
                      <Input
                        id="brief-normal"
                        inputMode="numeric"
                        className="h-11"
                        value={state.normalPrice}
                        aria-invalid={!!shownErrors.normalPrice}
                        onChange={(e) => patch({ normalPrice: e.target.value.replace(/[^\d]/g, "") })}
                      />
                    </FieldShell>
                  ) : null}
                  {promoFields.includes("promoPriceIdr") ? (
                    <FieldShell htmlFor="brief-promo" label={t("promo.promoPrice")} required error={shownErrors.promoPrice}>
                      <Input
                        id="brief-promo"
                        inputMode="numeric"
                        className="h-11"
                        value={state.promoPrice}
                        aria-invalid={!!shownErrors.promoPrice}
                        onChange={(e) => patch({ promoPrice: e.target.value.replace(/[^\d]/g, "") })}
                      />
                    </FieldShell>
                  ) : null}
                  {promoFields.includes("startDate") ? (
                    <FieldShell htmlFor="brief-start" label={t("promo.startDate")} error={shownErrors.startDate}>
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
                    <FieldShell htmlFor="brief-end" label={t("promo.endDate")} error={shownErrors.endDate}>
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
                    counter={t("counter", { count: state.headline.length, max: BRIEF_LIMITS.promoHeadline.maxLength })}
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

        <FormSection title={t("sections.channels")} hint={t("channels.hint")}>
          <ChannelPicker
            channels={options.channels}
            value={state.channels}
            onChange={(channels) => patch({ channels })}
          />
        </FormSection>

        {visible("facts") || visible("claims") || visible("keyMessage") ? (
          <FormSection title={t("sections.details")}>
            {visible("facts") ? (
              <TextListField
                namespace="studio.facts"
                items={state.facts}
                onChange={(facts) => patch({ facts })}
                maxItems={BRIEF_LIMITS.facts.maxItems}
                maxLength={BRIEF_LIMITS.facts.maxLength}
                required={req("facts")}
              />
            ) : null}
            {visible("claims") ? (
              <ClaimsField
                claims={state.claims}
                onChange={(claims) => patch({ claims })}
                required={req("claims")}
              />
            ) : null}
            {visible("keyMessage") ? (
              <FieldShell
                htmlFor="brief-key-message"
                label={t("keyMessage.label")}
                hint={t("keyMessage.hint")}
                required={req("keyMessage")}
                counter={t("counter", { count: state.keyMessage.length, max: BRIEF_LIMITS.keyMessage.maxLength })}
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

        {visible("showHalalMark") || visible("showRegistration") || visible("useStorePhotos") ? (
          <FormSection title={t("sections.display")}>
            <RegulatedToggles
              product={product}
              showHalalMark={state.showHalalMark}
              showRegistration={state.showRegistration}
              useStorePhotos={state.useStorePhotos}
              onChange={patch}
              visible={visible}
              findings={findings}
            />
          </FormSection>
        ) : null}

        {visible("presetId") ? (
          <FormSection title={t("sections.style")} hint={t("presets.hint")}>
            <PresetPicker
              presets={options.presets}
              value={state.presetId}
              onChange={(presetId) => patch({ presetId })}
            />
          </FormSection>
        ) : null}

        {styleRefs ? (
          <FormSection title={t("styleRefs.title")} hint={t("styleRefs.hint")}>
            <StyleReferences
              brandId={styleRefs.brandId}
              skuId={state.productSkuClusterId}
              occasion={state.occasion}
              channelIds={state.channels}
              presetId={state.presetId}
              pins={pins}
              onPinsChange={(next) => {
                setPins(next);
                setRefusal(null);
              }}
              styleMemory={styleMemory}
              onStyleMemoryChange={setStyleMemory}
              notice={styleRefs.notice}
            />
          </FormSection>
        ) : null}

        {visible("languages") ? (
          <FormSection title={t("sections.languages")}>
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

        {visible("imageEngine") && catalog && !skipsGeneration ? (
          <FormSection title={t("sections.engine")}>
            <EnginePicker
              catalog={catalog}
              estimates={estimateKey === null ? null : (currentEstimate?.estimates ?? null)}
              estimatesLoading={estimateLoading}
              onChange={setEngine}
            />
          </FormSection>
        ) : null}

        <PrecheckPanel
            precheck={currentPrecheck ?? (checking ? (precheck?.value ?? null) : null)}
            checking={checking}
            error={currentPrecheckError}
            confirmations={state.confirmations}
            onConfirm={onConfirm}
            onRetry={() => {
              setPrecheckError(null);
              setPrecheckNonce((n) => n + 1);
            }}
            disabled={!canStart}
          />

        {refusal ? <RefusalBanner error={refusal} onDismiss={() => setRefusal(null)} /> : null}
        {showErrors && hasFieldErrors ? (
          <MessageBar intent="error">{t("fixErrors")}</MessageBar>
        ) : null}
        {refusalAt === "claims" && majorsOpen.length > 0 ? (
          <MessageBar intent="warning">{t("claims.confirmNeeded")}</MessageBar>
        ) : null}

      {openHighlights > 0 ? (
        <MessageBar intent="warning">{tVoice("applied.startBlocked", { count: openHighlights })}</MessageBar>
      ) : null}
        <p className="text-caption text-neutral-fg3">{t("startHint")}</p>
        <EstimateBar
          estimate={currentEstimate}
          selected={skipsGeneration ? (currentEstimate?.estimates[0] ?? null) : selectedEstimate}
          loading={estimateLoading}
          incomplete={estimateKey === null}
          canStart={startEnabled}
          starting={starting}
          onStart={onStart}
        />
      </form>
    </div>
    </PlaybookAskProvider>
  );
}

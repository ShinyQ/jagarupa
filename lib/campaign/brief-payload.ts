import {
  BRIEF_LIMITS,
  type BriefLanguage,
  type CampaignBrief,
  type CampaignGoal,
  type CampaignOccasion,
  type CampaignOptions,
  type Promo,
  type PromoType,
  type RegistrationDisplay,
} from "@/lib/types/campaign";
import type { EngineSelection } from "@/lib/types/images";
import type { MajorConfirmation } from "@/lib/types/rules";

/**
 * Pure state and payload helpers of the Studio brief (006 FR-001 to FR-011).
 * The 3-step wizard (017) and its tests share them so the request payload
 * stays the one the single page form sent.
 */

const RUPIAH_PATTERN = /^\d{1,10}$/;

/** Promo fields shown per promo type (mirrors services/api/config/brief_catalog.yaml). */
export const PROMO_FIELDS: Record<PromoType, Array<keyof Promo>> = {
  none: [],
  percent_discount: ["percent", "startDate", "endDate"],
  price_cut: ["normalPriceIdr", "promoPriceIdr", "startDate", "endDate"],
  free_shipping: ["startDate", "endDate"],
  bundle: ["promoPriceIdr", "startDate", "endDate"],
};

export type BriefFormState = {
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

/** Client checked fields, in form order; every one belongs to the Promo step. */
export const FIELD_ERROR_KEYS = [
  "price",
  "percent",
  "normalPrice",
  "promoPrice",
  "startDate",
  "endDate",
] as const;
export type FieldErrorKey = (typeof FIELD_ERROR_KEYS)[number];

/** Message key under `studio.promo.errors`. */
export type FieldErrorCode =
  | "wholeRupiah"
  | "percentRange"
  | "promoPriceNotLower"
  | "endBeforeStart"
  | "inPast";
export type FieldErrorCodes = Partial<Record<FieldErrorKey, FieldErrorCode>>;

export type BriefStyleInput = {
  pins: Array<{ assetId: string }>;
  styleMemory: boolean;
} | null;

/** Brief built from the form; a missing product is omitted (estimate and pre-check). */
export type BuiltBrief = Omit<CampaignBrief, "productSkuClusterId"> & {
  productSkuClusterId?: string;
};

export function todayInJakarta(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Jakarta",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

function numberText(value: number | undefined): string {
  return typeof value === "number" ? String(value) : "";
}

export function toInt(text: string): number | undefined {
  return RUPIAH_PATTERN.test(text.trim()) ? Number(text.trim()) : undefined;
}

export function initialBriefState(
  options: CampaignOptions,
  brief: CampaignBrief | null,
): BriefFormState {
  const defaultPreset =
    options.presets.find((p) => p.isDefault)?.presetId ?? "auto";
  const firstReady =
    options.products.find((p) => p.cutoutReady)?.skuClusterId ??
    options.products[0]?.skuClusterId ??
    null;
  const knownProduct =
    brief &&
    options.products.some((p) => p.skuClusterId === brief.productSkuClusterId)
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
      (brief.presetId === "auto" ||
        options.presets.some((p) => p.presetId === brief.presetId))
        ? brief.presetId
        : defaultPreset,
    english: brief?.languages.includes("en") ?? false,
    keyMessage: brief?.keyMessage ?? "",
    confirmations: {},
  };
}

/** Brief built from the form; a missing product is omitted (estimate and pre-check). */
export function buildBrief(
  state: BriefFormState,
  options: CampaignOptions,
  engine: Pick<EngineSelection, "imageEngine" | "allowFallback"> | null,
  fromRunId: string | null,
  style: BriefStyleInput,
  revisionOf: string | null = null,
): BuiltBrief {
  const languages: BriefLanguage[] =
    state.english && options.languages.includes("en") ? ["id", "en"] : ["id"];
  const promoFields = PROMO_FIELDS[state.promoType];
  const promo: Promo = { type: state.promoType };
  if (promoFields.includes("percent")) promo.percent = toInt(state.percent);
  if (promoFields.includes("normalPriceIdr"))
    promo.normalPriceIdr = toInt(state.normalPrice);
  if (promoFields.includes("promoPriceIdr"))
    promo.promoPriceIdr = toInt(state.promoPrice);
  if (promoFields.includes("startDate") && state.startDate)
    promo.startDate = state.startDate;
  if (promoFields.includes("endDate") && state.endDate)
    promo.endDate = state.endDate;
  if (state.promoType !== "none" && state.headline.trim())
    promo.headline = state.headline.trim();
  for (const key of Object.keys(promo) as Array<keyof Promo>) {
    if (promo[key] === undefined) delete promo[key];
  }
  const product = options.products.find(
    (p) => p.skuClusterId === state.productSkuClusterId,
  );
  const facts = state.facts.map((f) => f.trim()).filter(Boolean);
  const claims = state.claims.map((c) => c.trim()).filter(Boolean);
  return {
    schemaVersion: 1,
    ...(state.productSkuClusterId
      ? { productSkuClusterId: state.productSkuClusterId }
      : {}),
    goal: state.goal,
    occasion: state.occasion,
    promo,
    ...(toInt(state.price) !== undefined
      ? { priceIdr: toInt(state.price) }
      : {}),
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
    ...(engine?.imageEngine
      ? { imageEngine: engine.imageEngine, allowFallback: engine.allowFallback }
      : {}),
    ...(fromRunId ? { fromRunId } : {}),
    ...(style && style.pins.length > 0
      ? { styleReferenceAssetIds: style.pins.map((p) => p.assetId) }
      : {}),
    ...(style ? { styleMemory: style.styleMemory } : {}),
    ...(revisionOf ? { revisionOf } : {}),
  };
}

/** Input of the campaign estimate: the brief without its text and link fields. */
export function estimateInputOf(brief: BuiltBrief) {
  return {
    ...brief,
    facts: undefined,
    claims: undefined,
    keyMessage: undefined,
    promo: undefined,
    fromRunId: undefined,
    styleReferenceAssetIds: undefined,
    styleMemory: undefined,
    revisionOf: undefined,
  };
}

/** Input of the rules pre-check: the brief without the engine, restore link and preset. */
export function precheckInputOf(brief: BuiltBrief) {
  return {
    ...brief,
    imageEngine: undefined,
    allowFallback: undefined,
    fromRunId: undefined,
    presetId: undefined,
  };
}

/** Client checks of the promo and price values; `today` is `YYYY-MM-DD` in Asia/Jakarta. */
export function briefFieldErrors(
  state: BriefFormState,
  today: string,
): FieldErrorCodes {
  const errors: FieldErrorCodes = {};
  const promoFields = PROMO_FIELDS[state.promoType];
  if (promoFields.includes("percent") && state.percent) {
    const n = toInt(state.percent);
    if (
      n === undefined ||
      n < BRIEF_LIMITS.promoPercent.min ||
      n > BRIEF_LIMITS.promoPercent.max
    ) {
      errors.percent = "percentRange";
    }
  }
  if (
    promoFields.includes("normalPriceIdr") &&
    state.normalPrice &&
    toInt(state.normalPrice) === undefined
  ) {
    errors.normalPrice = "wholeRupiah";
  }
  if (
    promoFields.includes("promoPriceIdr") &&
    state.promoPrice &&
    toInt(state.promoPrice) === undefined
  ) {
    errors.promoPrice = "wholeRupiah";
  }
  const normal = toInt(state.normalPrice);
  const promoPrice = toInt(state.promoPrice);
  if (
    promoFields.includes("normalPriceIdr") &&
    normal !== undefined &&
    promoPrice !== undefined &&
    promoPrice >= normal
  ) {
    errors.promoPrice = "promoPriceNotLower";
  }
  if (state.price && toInt(state.price) === undefined)
    errors.price = "wholeRupiah";
  if (
    promoFields.includes("endDate") &&
    state.startDate &&
    state.endDate &&
    state.endDate < state.startDate
  ) {
    errors.endDate = "endBeforeStart";
  }
  if (
    promoFields.includes("endDate") &&
    state.endDate &&
    state.endDate < today
  ) {
    errors.endDate = errors.endDate ?? "inPast";
  }
  if (
    promoFields.includes("startDate") &&
    state.startDate &&
    state.startDate < today &&
    !state.endDate
  ) {
    errors.startDate = "inPast";
  }
  return errors;
}

import {
  type BriefFormState,
  FIELD_ERROR_KEYS,
  type FieldErrorCodes,
} from "./brief-payload";

/**
 * Steps of the Studio brief wizard (017 design 4.1): Product, Promo, Style.
 * One table maps every brief field (and every client checked form field) to
 * the step that owns it, so validation and refusals route to that step.
 */
export const BRIEF_STEPS = ["product", "promo", "style"] as const;
export type BriefStepId = (typeof BRIEF_STEPS)[number];
export type BriefStep = 1 | 2 | 3;
export const BRIEF_STEP_COUNT = BRIEF_STEPS.length;

export const BRIEF_FIELD_STEP: Record<string, BriefStep> = {
  productSkuClusterId: 1,
  productAssetId: 1,
  goal: 2,
  occasion: 2,
  promo: 2,
  promoType: 2,
  percent: 2,
  normalPrice: 2,
  promoPrice: 2,
  startDate: 2,
  endDate: 2,
  headline: 2,
  priceIdr: 2,
  price: 2,
  channels: 2,
  presetId: 3,
  facts: 3,
  claims: 3,
  keyMessage: 3,
  showHalalMark: 3,
  showRegistration: 3,
  registrationDisplay: 3,
  useStorePhotos: 3,
  styleReferenceAssetIds: 3,
  styleMemory: 3,
  languages: 3,
  english: 3,
  imageEngine: 3,
  allowFallback: 3,
  confirmations: 3,
  majorConfirmations: 3,
  confirmedMajorRuleIds: 3,
};

/** Style step fields kept in the "More options" panel. */
export const MORE_OPTIONS_FIELDS = new Set([
  "facts",
  "claims",
  "keyMessage",
  "showHalalMark",
  "showRegistration",
  "registrationDisplay",
  "useStorePhotos",
  "styleReferenceAssetIds",
  "styleMemory",
  "languages",
  "english",
  "imageEngine",
  "allowFallback",
]);

/** Step owning a field name or path (`promo.percent`, `claims[1]`); unknown fields stay on Style. */
export function stepOfField(field: string | null): BriefStep {
  if (!field) return 3;
  const top = /^([A-Za-z]+)/.exec(field)?.[1] ?? field;
  return BRIEF_FIELD_STEP[top] ?? 3;
}

export function parseBriefStep(
  value: string | null | undefined,
): BriefStep | null {
  return value === "1" || value === "2" || value === "3"
    ? (Number(value) as BriefStep)
    : null;
}

/**
 * First field that blocks leaving a step, in form order, or null. Only the
 * checks the single page form already made: a product, at least one channel
 * and the promo value errors.
 */
export function stepIssue(
  step: BriefStep,
  state: Pick<BriefFormState, "productSkuClusterId" | "channels">,
  fieldErrors: FieldErrorCodes,
): string | null {
  if (step === 1)
    return state.productSkuClusterId ? null : "productSkuClusterId";
  if (step === 2) {
    const first = FIELD_ERROR_KEYS.find((key) => fieldErrors[key]);
    if (first) return first;
    return state.channels.length > 0 ? null : "channels";
  }
  return null;
}

/** First step with an issue across the whole brief, or null when every step is complete. */
export function firstIssue(
  state: Pick<BriefFormState, "productSkuClusterId" | "channels">,
  fieldErrors: FieldErrorCodes,
): { step: BriefStep; field: string } | null {
  for (const step of [1, 2, 3] as const) {
    const field = stepIssue(step, state, fieldErrors);
    if (field) return { step, field };
  }
  return null;
}

/**
 * Step actually shown for a requested step: a step after an incomplete one
 * resolves to the first incomplete step (contracts/studio-wizard.md rule 4).
 */
export function resolveBriefStep(
  requested: BriefStep,
  state: Pick<BriefFormState, "productSkuClusterId" | "channels">,
  fieldErrors: FieldErrorCodes,
): BriefStep {
  const issue = firstIssue(state, fieldErrors);
  return issue && issue.step < requested ? issue.step : requested;
}

/**
 * Step shown without `?step=`: a fresh brief starts at Product; a prefilled
 * brief (restore, revision, style reference) opens its first incomplete step,
 * or Style when everything is filled in.
 */
export function defaultBriefStep(
  prefilled: boolean,
  state: Pick<BriefFormState, "productSkuClusterId" | "channels">,
  fieldErrors: FieldErrorCodes,
): BriefStep {
  if (!prefilled) return 1;
  return firstIssue(state, fieldErrors)?.step ?? 3;
}

/** Channels preselected on a brief without prefilled channels (017 design 4.1). */
export const DEFAULT_CHANNELS = ["shopee_main", "wa_status_9x16"] as const;

/**
 * Shopee and WA Status when no prefill sets channels and the options offer
 * both; otherwise the channels unchanged.
 */
export function defaultChannels(
  channels: string[],
  offered: ReadonlyArray<{ id: string }>,
): string[] {
  if (channels.length > 0) return channels;
  const ids = new Set(offered.map((c) => c.id));
  return DEFAULT_CHANNELS.every((id) => ids.has(id))
    ? [...DEFAULT_CHANNELS]
    : channels;
}

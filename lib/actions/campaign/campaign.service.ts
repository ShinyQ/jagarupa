import { ActionError } from "@/lib/actions/action-result";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import {
  ASSET_ID_PATTERN,
  BRIEF_LIMITS,
  type BriefLanguage,
  CAMPAIGN_GOALS,
  CAMPAIGN_OCCASIONS,
  type CampaignBrief,
  CANDIDATE_ID_PATTERN,
  CHANNEL_ID_PATTERN,
  CHIP_IDS,
  type ChipItem,
  type PartialCampaignBrief,
  PRESET_ID_PATTERN,
  type Promo,
  PROMO_TYPES,
  REGISTRATION_TYPES,
  type RegistrationDisplay,
  REPLAY_ID_PATTERN,
  RULE_ID_PATTERN,
  SKU_ID_PATTERN,
} from "@/lib/types/campaign";
import { APPROVAL_ID_PATTERN } from "@/lib/types/approval";
import { MAX_STYLE_REFS } from "@/lib/types/campaign-library";
import { ENGINE_ID_PATTERN } from "@/lib/types/images";
import { VOICE_BRIEF_ID_PATTERN } from "@/lib/types/voice";
import {
  FINGERPRINT_PATTERN,
  type MajorConfirmation,
  OTHER_REASON_ID,
  REASON_ID_PATTERN,
  REASON_TEXT_LIMITS,
} from "@/lib/types/rules";

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const LANGUAGE_PATTERN = /^(id|en)$/;
const MAX_CHIPS = 28;

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid campaign brief", { field });
}

function oneOf<T extends string>(
  list: readonly T[],
  value: unknown,
  field: string,
): T {
  if (typeof value !== "string" || !(list as readonly string[]).includes(value)) {
    invalid(field);
  }
  return value as T;
}

function matching(pattern: RegExp, value: unknown, field: string): string {
  if (typeof value !== "string" || !pattern.test(value)) invalid(field);
  return value;
}

function intIn(value: unknown, min: number, max: number, field: string): number {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < min ||
    value > max
  ) {
    invalid(field);
  }
  return value;
}

function bool(value: unknown, field: string): boolean {
  if (typeof value !== "boolean") invalid(field);
  return value;
}

function shortText(
  value: unknown,
  maxLength: number,
  field: string,
): string | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "string") invalid(field);
  const trimmed = value.trim();
  if (trimmed.length > maxLength) invalid(field);
  return trimmed.length > 0 ? trimmed : undefined;
}

function textList(
  value: unknown,
  limits: { maxItems: number; maxLength: number },
  field: string,
): string[] | undefined {
  if (value === undefined || value === null) return undefined;
  if (!Array.isArray(value)) invalid(field);
  const items = value
    .map((item) => shortText(item, limits.maxLength, field))
    .filter((item): item is string => item !== undefined);
  if (items.length > limits.maxItems) invalid(field);
  return items.length > 0 ? items : undefined;
}

function uniqueList(
  value: unknown,
  pattern: RegExp,
  min: number,
  max: number,
  field: string,
): string[] {
  if (!Array.isArray(value)) invalid(field);
  const items = [
    ...new Set(value.map((item) => matching(pattern, item, field))),
  ];
  if (items.length < min || items.length > max) invalid(field);
  return items;
}

function sanitizePromo(value: unknown): Promo | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "object") invalid("promo");
  const raw = value as Record<string, unknown>;
  const promo: Promo = { type: oneOf(PROMO_TYPES, raw.type, "promo.type") };
  const price = BRIEF_LIMITS.priceIdr;
  if (raw.percent !== undefined) {
    promo.percent = intIn(
      raw.percent,
      BRIEF_LIMITS.promoPercent.min,
      BRIEF_LIMITS.promoPercent.max,
      "promo.percent",
    );
  }
  if (raw.normalPriceIdr !== undefined) {
    promo.normalPriceIdr = intIn(
      raw.normalPriceIdr,
      price.min,
      price.max,
      "promo.normalPriceIdr",
    );
  }
  if (raw.promoPriceIdr !== undefined) {
    promo.promoPriceIdr = intIn(
      raw.promoPriceIdr,
      price.min,
      price.max,
      "promo.promoPriceIdr",
    );
  }
  if (
    promo.normalPriceIdr !== undefined &&
    promo.promoPriceIdr !== undefined &&
    promo.promoPriceIdr >= promo.normalPriceIdr
  ) {
    invalid("promo.promoPriceIdr");
  }
  if (raw.startDate !== undefined) {
    promo.startDate = matching(DATE_PATTERN, raw.startDate, "promo.startDate");
  }
  if (raw.endDate !== undefined) {
    promo.endDate = matching(DATE_PATTERN, raw.endDate, "promo.endDate");
  }
  if (promo.startDate && promo.endDate && promo.endDate < promo.startDate) {
    invalid("promo.endDate");
  }
  const headline = shortText(
    raw.headline,
    BRIEF_LIMITS.promoHeadline.maxLength,
    "promo.headline",
  );
  if (headline) promo.headline = headline;
  return promo;
}

/**
 * Whitelists and bounds a brief before it leaves the web tier (FR-001, FR-005).
 * The api validates again against campaign-brief.v1; this keeps unknown fields
 * and oversized text out of the request. `partial` relaxes the product
 * requirement for the estimate and the pre-check.
 */
export function sanitizeBrief(input: unknown, partial: false): CampaignBrief;
export function sanitizeBrief(
  input: unknown,
  partial: true,
): PartialCampaignBrief;
export function sanitizeBrief(
  input: unknown,
  partial: boolean,
): CampaignBrief | PartialCampaignBrief {
  if (!input || typeof input !== "object") invalid("brief");
  const raw = input as Record<string, unknown>;
  const brief: PartialCampaignBrief = {
    schemaVersion: 1,
    goal: oneOf(CAMPAIGN_GOALS, raw.goal, "goal"),
    channels: uniqueList(
      raw.channels,
      CHANNEL_ID_PATTERN,
      BRIEF_LIMITS.channels.minItems,
      BRIEF_LIMITS.channels.maxItems,
      "channels",
    ),
    languages: uniqueList(
      raw.languages,
      LANGUAGE_PATTERN,
      1,
      2,
      "languages",
    ) as BriefLanguage[],
  };

  if (raw.productSkuClusterId !== undefined || !partial) {
    brief.productSkuClusterId = matching(
      SKU_ID_PATTERN,
      raw.productSkuClusterId,
      "productSkuClusterId",
    );
  }
  if (raw.productAssetId !== undefined) {
    brief.productAssetId = matching(
      ASSET_ID_PATTERN,
      raw.productAssetId,
      "productAssetId",
    );
  }
  if (raw.occasion !== undefined) {
    brief.occasion = oneOf(CAMPAIGN_OCCASIONS, raw.occasion, "occasion");
  }
  const promo = sanitizePromo(raw.promo);
  if (promo) brief.promo = promo;
  if (raw.priceIdr !== undefined) {
    brief.priceIdr = intIn(
      raw.priceIdr,
      BRIEF_LIMITS.priceIdr.min,
      BRIEF_LIMITS.priceIdr.max,
      "priceIdr",
    );
  }
  const facts = textList(raw.facts, BRIEF_LIMITS.facts, "facts");
  if (facts) brief.facts = facts;
  const claims = textList(raw.claims, BRIEF_LIMITS.claims, "claims");
  if (claims) brief.claims = claims;
  if (raw.showHalalMark !== undefined) {
    brief.showHalalMark = bool(raw.showHalalMark, "showHalalMark");
  }
  if (raw.showRegistration !== undefined) {
    brief.showRegistration = oneOf<RegistrationDisplay>(
      ["none", ...REGISTRATION_TYPES],
      raw.showRegistration,
      "showRegistration",
    );
  }
  if (raw.useStorePhotos !== undefined) {
    brief.useStorePhotos = bool(raw.useStorePhotos, "useStorePhotos");
  }
  if (raw.presetId !== undefined) {
    brief.presetId = matching(PRESET_ID_PATTERN, raw.presetId, "presetId");
  }
  const keyMessage = shortText(
    raw.keyMessage,
    BRIEF_LIMITS.keyMessage.maxLength,
    "keyMessage",
  );
  if (keyMessage) brief.keyMessage = keyMessage;
  if (raw.imageEngine !== undefined) {
    brief.imageEngine = matching(ENGINE_ID_PATTERN, raw.imageEngine, "imageEngine");
  }
  if (raw.allowFallback !== undefined) {
    brief.allowFallback = bool(raw.allowFallback, "allowFallback");
  }
  if (raw.confirmedMajorRuleIds !== undefined) {
    const ids = uniqueList(
      raw.confirmedMajorRuleIds,
      RULE_ID_PATTERN,
      0,
      BRIEF_LIMITS.confirmedMajorRuleIds.maxItems,
      "confirmedMajorRuleIds",
    );
    if (ids.length > 0) brief.confirmedMajorRuleIds = ids;
  }
  const confirmations = sanitizeMajorConfirmations(raw.majorConfirmations);
  if (confirmations) brief.majorConfirmations = confirmations;
  if (raw.fromRunId !== undefined) {
    brief.fromRunId = matching(RUN_ID_PATTERN, raw.fromRunId, "fromRunId");
  }
  if (raw.styleReferenceAssetIds !== undefined) {
    const ids = uniqueList(
      raw.styleReferenceAssetIds,
      ASSET_ID_PATTERN,
      0,
      MAX_STYLE_REFS,
      "styleReferenceAssetIds",
    );
    if (ids.length > 0) brief.styleReferenceAssetIds = ids;
  }
  if (raw.styleMemory !== undefined) {
    brief.styleMemory = bool(raw.styleMemory, "styleMemory");
  }
  if (raw.voiceBriefId !== undefined) {
    brief.voiceBriefId = matching(VOICE_BRIEF_ID_PATTERN, raw.voiceBriefId, "voiceBriefId");
  }
  if (raw.revisionOf !== undefined) {
    brief.revisionOf = matching(APPROVAL_ID_PATTERN, raw.revisionOf, "revisionOf");
  }
  return brief;
}

/**
 * 008 MAJOR confirmations with a reason (campaign-brief.v1 patch, FR-047, FR-051).
 * Reason text (10 to 300 chars) is kept for any reason id, so pack reasons in the
 * finding's `confirmReasonsRequiringText` pass through; "other" always needs it.
 */
function sanitizeMajorConfirmations(value: unknown): MajorConfirmation[] | undefined {
  if (value === undefined || value === null) return undefined;
  if (!Array.isArray(value) || value.length > BRIEF_LIMITS.majorConfirmations.maxItems) {
    invalid("majorConfirmations");
  }
  const seen = new Set<string>();
  const out: MajorConfirmation[] = [];
  for (const item of value) {
    const raw = (item ?? {}) as Record<string, unknown>;
    const entry: MajorConfirmation = {
      ruleId: matching(RULE_ID_PATTERN, raw.ruleId, "majorConfirmations"),
      findingFingerprint: matching(FINGERPRINT_PATTERN, raw.findingFingerprint, "majorConfirmations"),
      reasonId: matching(REASON_ID_PATTERN, raw.reasonId, "majorConfirmations"),
    };
    const text = shortText(raw.reasonText, REASON_TEXT_LIMITS.max, "majorConfirmations");
    if (text !== undefined) {
      if (text.length < REASON_TEXT_LIMITS.min) invalid("majorConfirmations");
      entry.reasonText = text;
    } else if (entry.reasonId === OTHER_REASON_ID) {
      invalid("majorConfirmations");
    }
    if (seen.has(entry.findingFingerprint)) continue;
    seen.add(entry.findingFingerprint);
    out.push(entry);
  }
  return out.length > 0 ? out : undefined;
}

export function assertRunId(runId: unknown): asserts runId is string {
  if (typeof runId !== "string" || !RUN_ID_PATTERN.test(runId)) {
    throw new ActionError("NOT_FOUND");
  }
}

export function assertCandidateId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !CANDIDATE_ID_PATTERN.test(id)) {
    throw new ActionError("CANDIDATE_NOT_FOUND");
  }
}

export function assertReplayId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !REPLAY_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

/** Keeps only catalog chips on candidate ids, without duplicates (FR-050). */
export function sanitizeChips(input: unknown, min: number): ChipItem[] {
  if (input === undefined || input === null) {
    if (min > 0) invalid("chips");
    return [];
  }
  if (!Array.isArray(input)) invalid("chips");
  const seen = new Set<string>();
  const chips: ChipItem[] = [];
  for (const item of input) {
    const raw = (item ?? {}) as Record<string, unknown>;
    const candidateId = matching(CANDIDATE_ID_PATTERN, raw.candidateId, "chips");
    const chip = oneOf(CHIP_IDS, raw.chip, "chips");
    const key = `${candidateId}:${chip}`;
    if (seen.has(key)) continue;
    seen.add(key);
    chips.push({ candidateId, chip });
  }
  if (chips.length < min || chips.length > MAX_CHIPS) invalid("chips");
  return chips;
}

export const JSON_HEADERS = { "Content-Type": "application/json" } as const;

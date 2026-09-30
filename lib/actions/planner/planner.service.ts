import { revalidatePath } from "next/cache";

import { ActionError } from "@/lib/actions/action-result";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import {
  BRIEF_LIMITS,
  CAMPAIGN_GOALS,
  CHANNEL_ID_PATTERN,
  PROMO_TYPES,
  REGISTRATION_TYPES,
  RULE_ID_PATTERN,
  SKU_ID_PATTERN,
} from "@/lib/types/campaign";
import { ENGINE_ID_PATTERN } from "@/lib/types/images";
import {
  BRAND_ID_PATTERN,
  CUSTOM_MOMENT_ID_PATTERN,
  type CustomMomentInput,
  ID_PROVINCES,
  ISO_DATE_PATTERN,
  MONTH_PATTERN,
  OCCURRENCE_ID_PATTERN,
  PLAN_ID_PATTERN,
  PLAN_ITEM_ID_PATTERN,
  type PlanCreate,
  type PlanItem,
  type PlannerSettingsInput,
  PLANNER_LIMITS,
  PLANNER_TIME_ZONES,
  PROMO_TYPE_FIELDS,
  type SeriesLook,
} from "@/lib/types/planner";

export const PLANNER_API = "/api/v1/planner";
export const JSON_HEADERS = { "Content-Type": "application/json" } as const;

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", "Invalid planner input", { field });
}

export function assertPlanId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !PLAN_ID_PATTERN.test(id)) throw new ActionError("PLAN_NOT_FOUND");
}

export function assertItemId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !PLAN_ITEM_ID_PATTERN.test(id)) {
    throw new ActionError("PLAN_ITEM_NOT_FOUND");
  }
}

export function assertCustomMomentId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !CUSTOM_MOMENT_ID_PATTERN.test(id)) {
    throw new ActionError("CUSTOM_MOMENT_NOT_FOUND");
  }
}

/** Plan etag for `If-Match` (412 PLAN_STALE when it no longer matches). */
export function assertEtag(etag: unknown): asserts etag is string {
  if (typeof etag !== "string" || etag.length === 0 || etag.length > 100) invalid("etag");
}

export function assertEstimateKey(key: unknown): asserts key is string {
  if (typeof key !== "string" || key.length === 0 || key.length > 200) invalid("estimateKey");
}

export function planPath(planId: string, suffix = ""): string {
  return `${PLANNER_API}/plans/${planId}${suffix}`;
}

export function itemPath(planId: string, itemId: string, action: string): string {
  return `${PLANNER_API}/plans/${planId}/items/${itemId}/${action}`;
}

export function ifMatch(etag: string, json = false): HeadersInit {
  return json ? { ...JSON_HEADERS, "If-Match": etag } : { "If-Match": etag };
}

/** Every planner page reads through Server Actions; refresh them after a write. */
export function revalidatePlanner(): void {
  revalidatePath(PLANNER_HREF, "layout");
}

function uniqueMatching(
  value: unknown,
  pattern: RegExp,
  min: number,
  max: number,
  field: string,
): string[] {
  if (!Array.isArray(value)) invalid(field);
  const items = [...new Set(value)];
  if (items.length < min || items.length > max) invalid(field);
  for (const item of items) {
    if (typeof item !== "string" || !pattern.test(item)) invalid(field);
  }
  return items as string[];
}

function text(value: unknown, max: number, field: string): string | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "string") invalid(field);
  const trimmed = value.trim();
  if (trimmed.length > max) invalid(field);
  return trimmed.length > 0 ? trimmed : undefined;
}

function price(value: unknown, field: string): number | undefined {
  if (value === undefined || value === null || value === "") return undefined;
  const { min, max } = BRIEF_LIMITS.priceIdr;
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) {
    invalid(field);
  }
  return value;
}

export function sanitizeSeriesLook(input: unknown): SeriesLook {
  if (!input || typeof input !== "object") invalid("seriesLook");
  const raw = input as Record<string, unknown>;
  const presetId = raw.presetId;
  const imageEngine = raw.imageEngine;
  if (typeof presetId !== "string" || !/^(auto|[a-z][a-z0-9_]{2,40})$/.test(presetId)) {
    invalid("seriesLook.presetId");
  }
  if (typeof imageEngine !== "string" || !ENGINE_ID_PATTERN.test(imageEngine)) {
    invalid("seriesLook.imageEngine");
  }
  const refs = raw.styleReferenceAssetIds ?? [];
  return {
    presetId,
    imageEngine,
    allowFallback: raw.allowFallback !== false,
    useStorePhotos: raw.useStorePhotos === true,
    styleReferenceAssetIds: uniqueMatching(refs, /^la-[0-9A-Za-z]{10,40}$/, 0, 2, "seriesLook.styleReferenceAssetIds"),
  };
}

export function sanitizePlanCreate(input: unknown): PlanCreate {
  if (!input || typeof input !== "object") invalid("plan");
  const raw = input as Record<string, unknown>;
  if (typeof raw.brandId !== "string" || !BRAND_ID_PATTERN.test(raw.brandId)) invalid("brandId");
  const period = (raw.period ?? {}) as Record<string, unknown>;
  if (typeof period.startMonth !== "string" || !MONTH_PATTERN.test(period.startMonth)) {
    invalid("period.startMonth");
  }
  const months = period.months;
  if (
    typeof months !== "number" ||
    !Number.isInteger(months) ||
    months < 1 ||
    months > PLANNER_LIMITS.maxMonths
  ) {
    invalid("period.months");
  }
  const occurrenceIds = uniqueMatching(
    raw.occurrenceIds,
    OCCURRENCE_ID_PATTERN,
    1,
    PLANNER_LIMITS.maxItemsPerPlan,
    "occurrenceIds",
  );
  const productSkuClusterIds = uniqueMatching(
    raw.productSkuClusterIds,
    SKU_ID_PATTERN,
    1,
    PLANNER_LIMITS.maxProductsPerPlan,
    "productSkuClusterIds",
  );
  if (occurrenceIds.length * productSkuClusterIds.length > PLANNER_LIMITS.maxItemsPerPlan) {
    throw new ActionError("PLAN_TOO_MANY_ITEMS", "Too many items", {
      max: PLANNER_LIMITS.maxItemsPerPlan,
    });
  }
  const channels = uniqueMatching(
    raw.channels,
    CHANNEL_ID_PATTERN,
    BRIEF_LIMITS.channels.minItems,
    BRIEF_LIMITS.channels.maxItems,
    "channels",
  );
  const body: PlanCreate = {
    brandId: raw.brandId,
    period: { startMonth: period.startMonth, months },
    occurrenceIds,
    productSkuClusterIds,
    channels,
  };
  const name = text(raw.name, 80, "name");
  if (name) body.name = name;
  if (raw.seriesLook !== undefined && raw.seriesLook !== null) {
    body.seriesLook = sanitizeSeriesLook(raw.seriesLook);
  }
  return body;
}

/** Fields the item brief sheet may change (006 field rules, no free prompt box). */
export type ItemBriefEdit = {
  goal?: string;
  keyMessage?: string | null;
  /** Whole promo; `null` or type `none` clears it. Fields outside the type are dropped. */
  promo?: {
    type: string;
    percent?: number | null;
    normalPriceIdr?: number | null;
    promoPriceIdr?: number | null;
    startDate?: string | null;
    endDate?: string | null;
    headline?: string | null;
  } | null;
  facts?: string[];
  claims?: string[];
  showHalalMark?: boolean;
  showRegistration?: string;
  languages?: string[];
  channels?: string[];
  startMode?: "scheduled" | "now";
  confirmedMajorRuleIds?: string[];
};

function textItems(value: unknown, limits: { maxItems: number; maxLength: number }, field: string) {
  if (!Array.isArray(value)) invalid(field);
  const items = value
    .map((entry) => text(entry, limits.maxLength, field))
    .filter((entry): entry is string => !!entry);
  if (items.length > limits.maxItems) invalid(field);
  return items.length > 0 ? items : null;
}

function sanitizeItemPromo(value: ItemBriefEdit["promo"]): PlanItem["brief"]["promo"] {
  if (value === null || value === undefined) return null;
  if (typeof value !== "object" || !(PROMO_TYPES as readonly string[]).includes(value.type)) {
    invalid("promo.type");
  }
  const type = value.type as (typeof PROMO_TYPES)[number];
  if (type === "none") return null;
  const fields: readonly string[] = PROMO_TYPE_FIELDS[type];
  const promo: NonNullable<PlanItem["brief"]["promo"]> = { type };
  if (fields.includes("percent")) {
    const { min, max } = BRIEF_LIMITS.promoPercent;
    const percent = value.percent;
    if (typeof percent !== "number" || !Number.isInteger(percent) || percent < min || percent > max) {
      invalid("promo.percent");
    }
    promo.percent = percent;
  }
  if (fields.includes("normalPriceIdr")) promo.normalPriceIdr = price(value.normalPriceIdr, "promo.normalPriceIdr") ?? null;
  if (fields.includes("promoPriceIdr")) promo.promoPriceIdr = price(value.promoPriceIdr, "promo.promoPriceIdr") ?? null;
  if (
    typeof promo.normalPriceIdr === "number" &&
    typeof promo.promoPriceIdr === "number" &&
    promo.promoPriceIdr >= promo.normalPriceIdr
  ) {
    invalid("promo.promoPriceIdr");
  }
  for (const key of ["startDate", "endDate"] as const) {
    const date = value[key];
    if (date === undefined || date === null || date === "") continue;
    if (typeof date !== "string" || !ISO_DATE_PATTERN.test(date)) invalid(`promo.${key}`);
    promo[key] = date;
  }
  if (promo.startDate && promo.endDate && promo.endDate < promo.startDate) invalid("promo.endDate");
  promo.headline = text(value.headline, BRIEF_LIMITS.promoHeadline.maxLength, "promo.headline") ?? null;
  return promo;
}

/**
 * Applies a bounded edit onto the item's stored brief. The api replaces the
 * whole brief, so the rest of it (product, occasion, look) is kept as is.
 */
export function applyItemEdit(
  item: PlanItem,
  input: unknown,
): {
  itemId: string;
  brief?: PlanItem["brief"];
  channels?: string[];
  startMode?: "scheduled" | "now";
  confirmedMajorRuleIds?: string[];
} {
  if (!input || typeof input !== "object") invalid("edit");
  const raw = input as ItemBriefEdit;
  const out: ReturnType<typeof applyItemEdit> = { itemId: item.itemId };
  const brief = { ...item.brief };
  let briefChanged = false;

  if (raw.goal !== undefined) {
    if (!(CAMPAIGN_GOALS as readonly string[]).includes(raw.goal)) invalid("goal");
    brief.goal = raw.goal as PlanItem["brief"]["goal"];
    briefChanged = true;
  }
  if ("keyMessage" in raw) {
    brief.keyMessage = text(raw.keyMessage, BRIEF_LIMITS.keyMessage.maxLength, "keyMessage") ?? null;
    briefChanged = true;
  }
  if ("promo" in raw) {
    brief.promo = sanitizeItemPromo(raw.promo);
    briefChanged = true;
  }
  if (raw.facts !== undefined) {
    brief.facts = textItems(raw.facts, BRIEF_LIMITS.facts, "facts");
    briefChanged = true;
  }
  if (raw.claims !== undefined) {
    brief.claims = textItems(raw.claims, BRIEF_LIMITS.claims, "claims");
    briefChanged = true;
  }
  if (raw.showHalalMark !== undefined) {
    if (typeof raw.showHalalMark !== "boolean") invalid("showHalalMark");
    brief.showHalalMark = raw.showHalalMark;
    briefChanged = true;
  }
  if (raw.showRegistration !== undefined) {
    if (!["none", ...REGISTRATION_TYPES].includes(raw.showRegistration)) invalid("showRegistration");
    brief.showRegistration = raw.showRegistration as PlanItem["brief"]["showRegistration"];
    briefChanged = true;
  }
  if (raw.languages !== undefined) {
    const languages = uniqueMatching(raw.languages, /^(id|en)$/, 1, 2, "languages");
    // Bahasa is always written; English is an optional translation (006 FR-005).
    if (!languages.includes("id")) invalid("languages");
    brief.languages = languages as PlanItem["brief"]["languages"];
    briefChanged = true;
  }
  if (briefChanged) out.brief = brief;
  if (raw.channels !== undefined) {
    out.channels = uniqueMatching(
      raw.channels,
      CHANNEL_ID_PATTERN,
      BRIEF_LIMITS.channels.minItems,
      BRIEF_LIMITS.channels.maxItems,
      "channels",
    );
  }
  if (raw.startMode !== undefined) {
    if (raw.startMode !== "scheduled" && raw.startMode !== "now") invalid("startMode");
    out.startMode = raw.startMode;
  }
  if (raw.confirmedMajorRuleIds !== undefined) {
    out.confirmedMajorRuleIds = uniqueMatching(
      raw.confirmedMajorRuleIds,
      RULE_ID_PATTERN,
      0,
      BRIEF_LIMITS.confirmedMajorRuleIds.maxItems,
      "confirmedMajorRuleIds",
    );
  }
  return out;
}

export function sanitizeSettings(input: unknown): PlannerSettingsInput {
  if (!input || typeof input !== "object") invalid("settings");
  const raw = input as Record<string, unknown>;
  if (!(PLANNER_TIME_ZONES as readonly unknown[]).includes(raw.timeZone)) invalid("timeZone");
  const province = raw.province === "" || raw.province === undefined ? null : raw.province;
  if (province !== null && !(ID_PROVINCES as readonly unknown[]).includes(province)) {
    invalid("province");
  }
  if (typeof raw.momentReminders !== "boolean") invalid("momentReminders");
  return {
    timeZone: raw.timeZone as PlannerSettingsInput["timeZone"],
    province: province as string | null,
    momentReminders: raw.momentReminders,
  };
}

export function sanitizeCustomMoment(input: unknown): CustomMomentInput {
  if (!input || typeof input !== "object") invalid("customMoment");
  const raw = input as Record<string, unknown>;
  const name = text(raw.name, PLANNER_LIMITS.customNameMaxLength, "name");
  if (!name) invalid("name");
  if (typeof raw.date !== "string" || !ISO_DATE_PATTERN.test(raw.date)) invalid("date");
  const body: CustomMomentInput = { name, date: raw.date };
  if (raw.endDate !== undefined && raw.endDate !== null && raw.endDate !== "") {
    if (typeof raw.endDate !== "string" || !ISO_DATE_PATTERN.test(raw.endDate)) invalid("endDate");
    if (raw.endDate < raw.date) invalid("endDate");
    body.endDate = raw.endDate;
  }
  return body;
}

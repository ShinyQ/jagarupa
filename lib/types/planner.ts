/**
 * 014 campaign planner web types, derived from the generated OpenAPI types
 * (contracts/openapi/api.snapshot.json) so they follow the frozen api surface.
 * Tenant ids never appear here: the api takes the tenant from the caller context.
 */

import type { components } from "@/lib/api-client/generated/schema";

type Schemas = components["schemas"];

export type CalendarView = Schemas["CalendarView"];
export type Occurrence = Schemas["OccurrenceView"];
export type OccurrenceKind = Occurrence["kind"];
export type DateStatus = Occurrence["dateStatus"];
export type PlannerSettings = Schemas["PlannerSettings"];
export type PlannerTimeZone = PlannerSettings["timeZone"];
export type CustomMoment = Schemas["CustomMoment"];
export type CustomMomentList = Schemas["CustomMomentList"];
export type Plan = Schemas["Plan"];
export type PlanState = Plan["state"];
export type PlanList = Schemas["PlanList"];
export type PlanItem = Schemas["PlanItem"];
export type PlanItemState = PlanItem["state"];
export type PlanItemFinding = Schemas["Finding"];
export type PlanAttention = Schemas["Attention"];
export type PlanNotice = Schemas["Notice"];
export type NoticeCode = PlanNotice["code"];
export type PlanTotals = Schemas["Totals"];
export type PlanCreate = Schemas["PlanCreate"];
export type PlanPatch = Schemas["PlanPatch"];
export type ItemEdit = Schemas["ItemEdit"];
export type SeriesLook = Schemas["SeriesLook"];
export type PlanEstimate = Schemas["PlanEstimate"];
export type PlanEstimateItem = Schemas["PlanEstimateItem"];
export type SeriesCheck = Schemas["SeriesCheck"];
export type SeriesStatus = SeriesCheck["status"];
export type NearDuplicate = Schemas["NearDuplicate"];
export type PlanPeriod = Schemas["Period"];

export const PLAN_ID_PATTERN = /^pl-[0-9A-Za-z]{10,40}$/;
export const PLAN_ITEM_ID_PATTERN = /^pi-[0-9A-Za-z]{10,40}$/;
export const CUSTOM_MOMENT_ID_PATTERN = /^cm-[0-9A-Za-z]{10,40}$/;
export const BRAND_ID_PATTERN = /^b-[0-9A-Za-z]{10,40}$/;
export const OCCURRENCE_ID_PATTERN =
  /^([a-z][a-z0-9_]{2,40}|cm-[0-9A-Za-z]{10,40}):[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
export const MONTH_PATTERN = /^[0-9]{4}-(0[1-9]|1[0-2])$/;
export const PROVINCE_PATTERN = /^ID-[A-Z]{2}$/;
export const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

/** services/api/config/planner.yaml `limits` (rules as data; the api re-checks). */
export const PLANNER_LIMITS = {
  maxItemsPerPlan: 24,
  /** PlanCreate.productSkuClusterIds and PlanPatch.addProductSkuClusterIds maxItems. */
  maxProductsPerPlan: 12,
  maxPlanNameLength: 60,
  maxMonths: 3,
  viewMonthsAhead: 12,
  maxCustomMoments: 10,
  customNameMaxLength: 40,
  customRangeMaxDays: 14,
  seriesMinItems: 2,
} as const;

/**
 * Promo fields per promo type (services/api/config/brief_catalog.yaml `promoTypes`,
 * which the Studio options do not expose); the api validates again.
 */
export const PROMO_TYPE_FIELDS = {
  none: [],
  percent_discount: ["percent", "startDate", "endDate"],
  price_cut: ["normalPriceIdr", "promoPriceIdr", "startDate", "endDate"],
  free_shipping: ["startDate", "endDate"],
  bundle: ["promoPriceIdr", "startDate", "endDate"],
} as const satisfies Record<string, readonly string[]>;

export const PLANNER_TIME_ZONES = [
  "Asia/Jakarta",
  "Asia/Makassar",
  "Asia/Jayapura",
] as const satisfies readonly PlannerTimeZone[];

/** Message key suffix under `planner.settings.tz` (slashes are not message-key friendly). */
export const TIME_ZONE_KEYS: Record<PlannerTimeZone, "wib" | "wita" | "wit"> = {
  "Asia/Jakarta": "wib",
  "Asia/Makassar": "wita",
  "Asia/Jayapura": "wit",
};

/** Indonesian provinces (ISO 3166-2:ID); labels live under `planner.provinces`. */
export const ID_PROVINCES = [
  "ID-AC",
  "ID-SU",
  "ID-SB",
  "ID-RI",
  "ID-KR",
  "ID-JA",
  "ID-SS",
  "ID-BB",
  "ID-BE",
  "ID-LA",
  "ID-JK",
  "ID-JB",
  "ID-BT",
  "ID-JT",
  "ID-YO",
  "ID-JI",
  "ID-BA",
  "ID-NB",
  "ID-NT",
  "ID-KB",
  "ID-KT",
  "ID-KS",
  "ID-KI",
  "ID-KU",
  "ID-SA",
  "ID-ST",
  "ID-SN",
  "ID-SG",
  "ID-GO",
  "ID-SR",
  "ID-MA",
  "ID-MU",
  "ID-PA",
  "ID-PB",
  "ID-PD",
  "ID-PE",
  "ID-PS",
  "ID-PT",
] as const;

export const PLAN_ITEM_STATES = [
  "draft",
  "scheduled",
  "waiting_credits",
  "queued",
  "running",
  "ready",
  "approved",
  "changes_requested",
  "needs_attention",
  "missed",
  "cancelled",
] as const satisfies readonly PlanItemState[];

/** Item attention codes with a `planner.attention.<CODE>` label (contracts/error-codes.md). */
export const ATTENTION_CODES = [
  "INSUFFICIENT_CREDITS",
  "G1_BLOCKED",
  "RULES_BLOCKER",
  "RULES_MAJOR_UNCONFIRMED",
  "PRODUCT_NOT_READY",
  "BRAND_KIT_NONE",
  "IMAGE_ENGINE_UNAVAILABLE",
  "MOMENT_REMOVED",
  "WINDOW_MISSED",
  "PLAN_ESTIMATE_CHANGED",
  "RUN_FAILED",
  "SAFETY_BLOCKED",
  "TENANT_SUSPENDED",
] as const;
export type AttentionCode = (typeof ATTENTION_CODES)[number];

export const NOTICE_CODES = [
  "MOMENT_DATE_UPDATED",
  "MOMENT_REMOVED",
  "STYLE_REF_DROPPED",
  "SERIES_LOOK_CHANGED",
  "PRESET_FALLBACK",
  "DUPLICATE_MOMENT_PRODUCT",
] as const satisfies readonly NoticeCode[];

/** Item states the seller may still edit or remove (data-model section 5). */
export const EDITABLE_ITEM_STATES: readonly PlanItemState[] = [
  "draft",
  "scheduled",
  "waiting_credits",
  "needs_attention",
  "missed",
];
/** Item states "Buat ulang" accepts (retry or recreate). */
export const RETRYABLE_ITEM_STATES: readonly PlanItemState[] = [
  "ready",
  "approved",
  "changes_requested",
  "needs_attention",
  "missed",
];
/** Item states "Buat sekarang" accepts. */
export const START_NOW_ITEM_STATES: readonly PlanItemState[] = [
  "scheduled",
  "waiting_credits",
  "needs_attention",
  "missed",
];
export const CANCELLABLE_ITEM_STATES: readonly PlanItemState[] = [
  "draft",
  "scheduled",
  "waiting_credits",
  "queued",
  "running",
  "needs_attention",
  "missed",
];

/** 010 notification kinds added by 014 (notification.v1.patch.json). */
export const PLANNER_NOTIFICATION_KINDS = [
  "moment_upcoming",
  "plan_items_waiting",
  "plan_item_attention",
] as const;
export type PlannerNotificationKind = (typeof PLANNER_NOTIFICATION_KINDS)[number];

export type PlannerNotification = {
  kind: PlannerNotificationKind;
  params: {
    momentNameKey?: string;
    /** `unverified` renders "perkiraan" next to the date (FR-004). */
    dateStatus?: "set" | "unverified" | "unset";
    date?: string;
    daysLeft?: number;
    count?: number;
  };
  planId?: string | null;
  momentId?: string | null;
  itemId?: string | null;
  createdAt?: string;
  read?: boolean;
};

/** Custom moment write body (the api forbids extra fields). */
export type CustomMomentInput = {
  name: string;
  date: string;
  endDate?: string | null;
};

/** Settings write body (etag goes in `If-Match`). */
export type PlannerSettingsInput = {
  timeZone: PlannerTimeZone;
  province: string | null;
  momentReminders: boolean;
};

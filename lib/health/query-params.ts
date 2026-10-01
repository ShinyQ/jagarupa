import {
  HEALTH_BRAND_ID_PATTERN,
  HEALTH_CHANNEL_ID_PATTERN,
  HEALTH_DATE_PATTERN,
  HEALTH_DEFAULT_DAYS,
  HEALTH_DEFAULT_PAGE_SIZE,
  HEALTH_ENGINE_ID_PATTERN,
  HEALTH_MAX_DAYS,
  HEALTH_PAGE_SIZES,
  HEALTH_PERIOD_PRESETS,
  HEALTH_PLAN_PATTERN,
  HEALTH_SAFETY_SEVERITY_PATTERN,
  type HealthFilters,
  type HealthPageSize,
  OPS_TENANT_SORTS,
  type OpsFilters,
  type OpsTenantSort,
  SAFETY_SOURCES,
  type SafetyEventFilters,
  type SafetySource,
} from "@/lib/types/health";

/**
 * Page address codec for the health dashboards (FR-008, FR-009): the period,
 * filters and table page live in searchParams so a view can be shared and
 * reloaded. Invalid values fall back to the defaults; the Server Actions
 * validate again before calling the api.
 */

export type RawSearchParams = Record<string, string | string[] | undefined>;

export type PeriodPreset = (typeof HEALTH_PERIOD_PRESETS)[number];
export type PeriodChoice = PeriodPreset | "custom";

export type HealthView = {
  period: PeriodChoice;
  filters: HealthFilters & { from: string; to: string };
  page: number;
  pageSize: HealthPageSize;
  refresh: boolean;
};

export type OpsView = {
  period: PeriodChoice;
  filters: OpsFilters & { from: string; to: string };
  sort: OpsTenantSort;
  page: number;
  pageSize: HealthPageSize;
  refresh: boolean;
};

const DAY_MS = 86_400_000;
const TIME_ZONE = "Asia/Jakarta";

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function match(value: string | undefined, pattern: RegExp): string | null {
  return value && pattern.test(value) ? value : null;
}

/** Today as `YYYY-MM-DD` in Asia/Jakarta. */
export function jakartaToday(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

function toUtcMs(date: string): number {
  return Date.parse(`${date}T00:00:00Z`);
}

export function addDays(date: string, days: number): string {
  return new Date(toUtcMs(date) + days * DAY_MS).toISOString().slice(0, 10);
}

/** Inclusive day count between two `YYYY-MM-DD` dates. */
export function spanDays(from: string, to: string): number {
  return Math.round((toUtcMs(to) - toUtcMs(from)) / DAY_MS) + 1;
}

export function isValidDate(value: unknown): value is string {
  if (typeof value !== "string" || !HEALTH_DATE_PATTERN.test(value)) {
    return false;
  }
  const ms = toUtcMs(value);
  return (
    !Number.isNaN(ms) && new Date(ms).toISOString().slice(0, 10) === value
  );
}

/** A valid custom range: ordered, at most 90 days, not after today. */
export function isValidRange(
  from: string,
  to: string,
  today: string = jakartaToday(),
): boolean {
  if (!isValidDate(from) || !isValidDate(to)) return false;
  if (from > to || to > today) return false;
  return spanDays(from, to) <= HEALTH_MAX_DAYS;
}

export function presetRange(days: number, today: string = jakartaToday()) {
  return { from: addDays(today, -(days - 1)), to: today };
}

function parsePeriod(sp: RawSearchParams): {
  period: PeriodChoice;
  from: string;
  to: string;
} {
  const raw = first(sp.period);
  const from = first(sp.from);
  const to = first(sp.to);
  if (raw === "custom" && from && to && isValidRange(from, to)) {
    return { period: "custom", from, to };
  }
  const preset =
    HEALTH_PERIOD_PRESETS.find((d) => String(d) === raw) ??
    (HEALTH_DEFAULT_DAYS as PeriodPreset);
  return { period: preset, ...presetRange(preset) };
}

function parsePage(sp: RawSearchParams) {
  const page = Number.parseInt(first(sp.page) ?? "1", 10);
  const size = Number.parseInt(first(sp.pageSize) ?? "", 10);
  return {
    page: Number.isFinite(page) && page >= 1 && page <= 10_000 ? page : 1,
    pageSize: (HEALTH_PAGE_SIZES as readonly number[]).includes(size)
      ? (size as HealthPageSize)
      : HEALTH_DEFAULT_PAGE_SIZE,
  };
}

export function parseHealthSearchParams(sp: RawSearchParams): HealthView {
  const { period, from, to } = parsePeriod(sp);
  return {
    period,
    filters: {
      from,
      to,
      brandId: match(first(sp.brandId), HEALTH_BRAND_ID_PATTERN),
      channelId: match(first(sp.channelId), HEALTH_CHANNEL_ID_PATTERN),
      engineId: match(first(sp.engineId), HEALTH_ENGINE_ID_PATTERN),
    },
    ...parsePage(sp),
    refresh: first(sp.refresh) === "1",
  };
}

export function parseOpsSearchParams(sp: RawSearchParams): OpsView {
  const { period, from, to } = parsePeriod(sp);
  const sort = first(sp.sort) ?? "";
  return {
    period,
    filters: {
      from,
      to,
      plan: match(first(sp.plan), HEALTH_PLAN_PATTERN),
      engineId: match(first(sp.engineId), HEALTH_ENGINE_ID_PATTERN),
    },
    sort: (OPS_TENANT_SORTS as readonly string[]).includes(sort)
      ? (sort as OpsTenantSort)
      : "mtdUsd",
    ...parsePage(sp),
    refresh: first(sp.refresh) === "1",
  };
}

type Params = Record<string, string | number | boolean | null | undefined>;

function build(params: Params): string {
  const out = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (
      value === null ||
      value === undefined ||
      value === false ||
      value === ""
    ) {
      continue;
    }
    out.set(key, String(value));
  }
  return out.toString();
}

export type HealthHrefInput = {
  period: PeriodChoice;
  filters: Partial<HealthFilters & OpsFilters>;
  page?: number;
  pageSize?: number;
  sort?: string;
};

/** Page address of a health view; defaults are omitted to keep links short. */
export function healthViewHref(pathname: string, view: HealthHrefInput): string {
  const custom = view.period === "custom";
  const query = build({
    period: view.period === HEALTH_DEFAULT_DAYS ? null : view.period,
    from: custom ? view.filters.from : null,
    to: custom ? view.filters.to : null,
    brandId: view.filters.brandId,
    channelId: view.filters.channelId,
    engineId: view.filters.engineId,
    plan: view.filters.plan,
    sort: view.sort && view.sort !== "mtdUsd" ? view.sort : null,
    page: view.page && view.page > 1 ? view.page : null,
    pageSize:
      view.pageSize && view.pageSize !== HEALTH_DEFAULT_PAGE_SIZE
        ? view.pageSize
        : null,
  });
  return query ? `${pathname}?${query}` : pathname;
}

/** Safety events drill-down filters from the page address (FR-018). */
export function parseSafetyEventSearchParams(
  sp: RawSearchParams,
): SafetyEventFilters {
  const source = first(sp.source);
  return {
    source: (SAFETY_SOURCES as readonly string[]).includes(source ?? "")
      ? (source as SafetySource)
      : null,
    severity: match(first(sp.severity), HEALTH_SAFETY_SEVERITY_PATTERN),
  };
}

/** Page address of the safety events list for a health view and source or severity. */
export function safetyEventsHref(
  pathname: string,
  view: HealthHrefInput,
  safety: Partial<SafetyEventFilters>,
): string {
  const base = healthViewHref(pathname, view);
  const extra = build({ source: safety.source, severity: safety.severity });
  if (!extra) return base;
  return `${base}${base.includes("?") ? "&" : "?"}${extra}`;
}

/** Api query string for the tenant filters (validated by the Server Actions). */
export function healthApiQuery(
  filters: Partial<HealthFilters>,
  extra: Params = {},
): string {
  return build({
    from: filters.from,
    to: filters.to,
    brandId: filters.brandId,
    channelId: filters.channelId,
    engineId: filters.engineId,
    ...extra,
  });
}

export function opsApiQuery(
  filters: Partial<OpsFilters>,
  extra: Params = {},
): string {
  return build({
    from: filters.from,
    to: filters.to,
    plan: filters.plan,
    engineId: filters.engineId,
    ...extra,
  });
}

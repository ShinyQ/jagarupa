import { formatNumber, formatRupiah } from "@/lib/i18n/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { HealthMetricUnit } from "@/lib/types/health";

/**
 * Health number formatting (FR-042): Rupiah through the 001 formatter, USD
 * with 3 decimals below one dollar, rates as percent, latencies in seconds.
 */

function intlLocale(locale: AppLocale): string {
  return locale === "id" ? "id-ID" : "en-US";
}

export function formatIdr(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "-";
  }
  return formatRupiah(Math.round(value));
}

export function formatUsd(
  value: number | null | undefined,
  locale: AppLocale,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "-";
  }
  const digits = Math.abs(value) < 1 ? 3 : 2;
  return new Intl.NumberFormat(intlLocale(locale), {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

/** Ratio 0..1 as percent, e.g. `57%` or `57,5%`. */
export function formatPercent(
  ratio: number | null | undefined,
  locale: AppLocale,
  fractionDigits = 0,
): string {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) {
    return "-";
  }
  return new Intl.NumberFormat(intlLocale(locale), {
    style: "percent",
    minimumFractionDigits: 0,
    maximumFractionDigits: fractionDigits,
  }).format(ratio);
}

export function formatDecimal(
  value: number | null | undefined,
  locale: AppLocale,
  fractionDigits = 1,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "-";
  }
  return new Intl.NumberFormat(intlLocale(locale), {
    minimumFractionDigits: 0,
    maximumFractionDigits: fractionDigits,
  }).format(value);
}

export function formatCount(
  value: number | null | undefined,
  locale: AppLocale,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "-";
  }
  return formatNumber(Math.round(value), locale);
}

/** Milliseconds as seconds with the SI unit, e.g. `52 s` or `4,2 s`. */
export function formatSeconds(
  ms: number | null | undefined,
  locale: AppLocale,
): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return "-";
  return `${formatDecimal(ms / 1000, locale, ms < 10_000 ? 1 : 0)} s`;
}

export function formatMetricValue(
  value: number | null | undefined,
  unit: HealthMetricUnit,
  locale: AppLocale,
): string {
  switch (unit) {
    case "ratio":
      return formatPercent(value, locale);
    case "usd":
      return formatUsd(value, locale);
    case "idr":
      return formatIdr(value);
    case "ms":
      return formatSeconds(value, locale);
    case "loops":
      return formatDecimal(value, locale, 2);
    case "score":
      return formatDecimal(value, locale, 1);
    case "count":
    case "credits":
      return formatCount(value, locale);
  }
}

/** Signed change against the previous period; ratios as percentage points. */
export function formatMetricDelta(
  delta: number | null | undefined,
  unit: HealthMetricUnit,
  locale: AppLocale,
): string | undefined {
  if (delta === null || delta === undefined || !Number.isFinite(delta)) {
    return undefined;
  }
  const sign = delta > 0 ? "+" : delta < 0 ? "-" : "";
  const abs = Math.abs(delta);
  const body =
    unit === "ratio"
      ? `${formatDecimal(abs * 100, locale, 1)} pp`
      : formatMetricValue(abs, unit, locale);
  return `${sign}${body}`;
}

/** Metrics where a lower value is better (a falling delta is shown as good). */
export const LOWER_IS_BETTER = new Set<string>([
  "avg_loops",
  "refusal_rate",
  "safety_events",
  "cost_per_run",
  "cost_per_asset",
  "latency_p50",
  "latency_p95",
]);

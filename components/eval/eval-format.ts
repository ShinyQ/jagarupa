import type { AppLocale } from "@/lib/i18n/locale";

function intl(locale: AppLocale): string {
  return locale === "id" ? "id-ID" : "en-US";
}

/** 0..1 share as a whole-number percentage string, or null. */
export function pct(value: number | null | undefined, locale: AppLocale): string | null {
  if (value === null || value === undefined || !Number.isFinite(value)) return null;
  return new Intl.NumberFormat(intl(locale), { maximumFractionDigits: 1 }).format(value * 100);
}

/** Plain number with at most `digits` decimals, or null. */
export function num(
  value: number | null | undefined,
  locale: AppLocale,
  digits = 2,
): string | null {
  if (value === null || value === undefined || !Number.isFinite(value)) return null;
  return new Intl.NumberFormat(intl(locale), { maximumFractionDigits: digits }).format(value);
}

export function seconds(ms: number | null | undefined, locale: AppLocale): string | null {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return null;
  return num(ms / 1000, locale, 1);
}

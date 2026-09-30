export const LOCALES = ["id", "en"] as const;
export type AppLocale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: AppLocale = "id";
export const LOCALE_COOKIE = "jr_locale";

export function isLocale(value: unknown): value is AppLocale {
  return value === "id" || value === "en";
}

"use client";

import { useLocale } from "next-intl";

import { type AppLocale, DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

export function useAppLocale(): AppLocale {
  const raw = useLocale();
  return isLocale(raw) ? raw : DEFAULT_LOCALE;
}

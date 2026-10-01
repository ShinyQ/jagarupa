"use client";

import { useLocale } from "next-intl";

import { type AppLocale, isLocale } from "@/lib/i18n/locale";

export function useAppLocale(): AppLocale {
  const raw = useLocale();
  return isLocale(raw) ? raw : "id";
}

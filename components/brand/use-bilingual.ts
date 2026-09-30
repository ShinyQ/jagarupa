"use client";

import { useLocale } from "next-intl";

import type { Bilingual } from "@/lib/actions/brand/brand.types";

/** Picks the Bahasa or English rendering of kit text for the active locale. */
export function useBilingual() {
  const locale = useLocale();
  return (value: Bilingual | null | undefined): string => {
    if (!value) return "";
    return locale === "en" ? value.en || value.id : value.id || value.en;
  };
}

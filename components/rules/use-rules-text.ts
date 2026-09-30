"use client";

import { useLocale, useTranslations } from "next-intl";

import { useCampaignText } from "@/components/campaign/use-campaign-text";
import type { BilingualText, DisplayFinding } from "@/lib/types/rules";

const REASON_ID = /^[a-z][a-z0-9_]{2,40}$/;

/**
 * Localized rules text. Rule explanations, titles and fix hints are pack data
 * in both languages (FR-033); only generic chrome comes from the message files.
 */
export function useRulesText() {
  const t = useTranslations("rules");
  const locale = useLocale() === "en" ? "en" : "id";
  const { findingNote } = useCampaignText();

  function pick(text: Partial<BilingualText> | null | undefined): string {
    if (!text) return "";
    return (locale === "en" ? text.en || text.id : text.id || text.en) ?? "";
  }

  /** Pack explanation in the active language; 006-shaped findings fall back to the message key. */
  function explanation(finding: DisplayFinding): string {
    const seller = pick(finding.explanation?.seller);
    return (
      seller || findingNote(finding.ruleId, finding.messageKey, finding.params)
    );
  }

  function reasonLabel(reasonId: string): string {
    const key = `confirm.reasons.${reasonId}`;
    if (REASON_ID.test(reasonId) && t.has(key)) return t(key);
    return t("confirm.reasons.fallback", { id: reasonId.replace(/_/g, " ") });
  }

  return { t, locale, pick, explanation, reasonLabel };
}

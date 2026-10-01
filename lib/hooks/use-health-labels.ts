import { useLocale, useTranslations } from "next-intl";

import { type AppLocale, DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type { FilterOption } from "@/lib/types/health";

const RULE_ID = /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;
const MESSAGE_KEY = /^[a-z][a-zA-Z0-9_.-]{2,127}$/;

/**
 * Localized labels for health data (FR-021, FR-042): rule titles come from
 * the 006/007 rule messages (`findings.<ruleId>`, then
 * `guardian.rules.<ruleId>.seller` when it needs no parameters) and fall back
 * to the rule id; filter options use their `labelKey`, then the api label.
 */
export function useHealthLabels() {
  const t = useTranslations();
  const raw = useLocale();
  const locale: AppLocale = isLocale(raw) ? raw : DEFAULT_LOCALE;

  function plain(key: string): string | null {
    if (!MESSAGE_KEY.test(key) || !t.has(key)) return null;
    try {
      const value = t.raw(key);
      if (typeof value !== "string" || value.includes("{")) return null;
      return t(key);
    } catch {
      return null;
    }
  }

  function ruleTitle(ruleId: string): string {
    if (!RULE_ID.test(ruleId)) return ruleId;
    return (
      plain(`findings.${ruleId}`) ??
      plain(`guardian.rules.${ruleId}.seller`) ??
      ruleId
    );
  }

  function optionLabel(option: FilterOption | undefined, id: string): string {
    if (option?.labelKey) {
      const label = plain(option.labelKey);
      if (label) return label;
    }
    return option?.label ?? id;
  }

  /** Label for an i18n key sent by the api (export headers, labels); falls back to the key tail. */
  function keyLabel(key: string, fallbackKey?: string): string {
    return (
      plain(key) ??
      (fallbackKey ? plain(fallbackKey) : null) ??
      key.split(".").pop() ??
      key
    );
  }

  return { t, locale, ruleTitle, optionLabel, keyLabel, tryLabel: plain };
}

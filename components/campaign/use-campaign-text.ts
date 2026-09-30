"use client";

import { useTranslations } from "next-intl";

import type { EventParams } from "@/lib/types/campaign";

type Translator = ReturnType<typeof useTranslations>;

function firstKey(t: Translator, keys: Array<string | undefined>): string | null {
  for (const key of keys) {
    if (key && t.has(key)) return key;
  }
  return null;
}

function scalarParams(params?: EventParams): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(params ?? {})) {
    out[key] = typeof value === "boolean" ? String(value) : value;
  }
  return out;
}

/**
 * Localized labels shared by the Studio components. Everything falls back to
 * a generic key, never to raw model or service output (FR-011, FR-073).
 */
export function useCampaignText() {
  const t = useTranslations();

  function presetLabel(presetId: string, labelKey?: string): string {
    if (presetId === "auto") return t("studio.presets.auto");
    const key = firstKey(t, [
      labelKey ? `${labelKey}.label` : undefined,
      `brand.preset.${presetId}.label`,
    ]);
    if (key) return t(key);
    if (labelKey && t.has(labelKey)) {
      try {
        return t(labelKey);
      } catch {
        // labelKey pointed at a namespace; use the generic label below.
      }
    }
    return t("studio.presets.fallback", { id: presetId.replace(/_/g, " ") });
  }

  function labelFor(labelKey: string, fallback: string): string {
    return t.has(labelKey) ? t(labelKey) : fallback;
  }

  function findingNote(ruleId: string, messageKey?: string, params?: EventParams): string {
    const key = firstKey(t, [messageKey, `findings.${ruleId}`]) ?? "findings.generic";
    try {
      return t(key, scalarParams(params));
    } catch {
      return t("findings.generic");
    }
  }

  function messageFor(messageKey: string | undefined, params: EventParams | undefined, fallbackKey: string): string {
    if (messageKey && t.has(messageKey)) {
      try {
        return t(messageKey, scalarParams(params));
      } catch {
        // Missing ICU argument: fall through to the generic text.
      }
    }
    return t(fallbackKey);
  }

  function errorText(code: string | undefined): string | null {
    if (!code) return null;
    const key = `errors.${code}`;
    return t.has(key) ? t(key) : null;
  }

  return { t, presetLabel, labelFor, findingNote, messageFor, errorText };
}

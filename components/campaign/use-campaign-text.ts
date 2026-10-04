"use client";

import { useTranslations } from "next-intl";

import { hasArgs } from "@/lib/i18n/message-args";
import type { EventParams } from "@/lib/types/campaign";

type Translator = ReturnType<typeof useTranslations>;

/** True only for a leaf string message (never a namespace object). */
function isMessage(t: Translator, key: string): boolean {
  if (!t.has(key)) return false;
  try {
    return typeof t.raw(key) === "string";
  } catch {
    return false;
  }
}

function firstKey(
  t: Translator,
  keys: Array<string | undefined>,
  params?: Record<string, unknown>,
): string | null {
  for (const key of keys) {
    if (key && isMessage(t, key) && hasArgs(String(t.raw(key)), params)) return key;
  }
  return null;
}

const FINDING_ID = /^[A-Za-z][A-Za-z0-9_-]{1,40}$/;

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
    // Unknown rule ids and message keys (for example from new rules packs) use the generic note.
    const byRule = FINDING_ID.test(ruleId) ? `findings.${ruleId}` : undefined;
    const key = firstKey(t, [messageKey, byRule], params) ?? "findings.generic";
    try {
      return t(key, scalarParams(params));
    } catch {
      return t("findings.generic");
    }
  }

  function messageFor(messageKey: string | undefined, params: EventParams | undefined, fallbackKey: string): string {
    if (messageKey && isMessage(t, messageKey) && hasArgs(String(t.raw(messageKey)), params)) {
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

  /** Fix hint from pre-check params: a message key when one exists, else the rules-pack text. */
  function fixHint(params?: EventParams): string | null {
    const raw = params?.fixHintKey ?? params?.fixHint;
    if (typeof raw !== "string" || !raw.trim()) return null;
    return isMessage(t, raw) ? t(raw) : raw.slice(0, 160);
  }

  return { t, presetLabel, labelFor, findingNote, messageFor, errorText, fixHint };
}

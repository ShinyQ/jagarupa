"use client";

import { useLocale, useTranslations } from "next-intl";

import { localizeError } from "@/lib/i18n/error-message";
import { type AppLocale, DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { attentionKey, noticeKey, occurrenceName } from "@/lib/planner/format";
import type { Occurrence } from "@/lib/types/planner";

/** 014 detail lines: [key under `errors.detail`, numeric params] (kept out of the shared
 * error module so other seller routes stay within the bundle budget). */
const PLANNER_DETAIL: Record<string, [string, string[]]> = {
  PLAN_CREDITS_INSUFFICIENT: ["INSUFFICIENT_CREDITS", ["available", "required"]],
  PLAN_LIMIT_REACHED: ["PLAN_LIMIT_REACHED", ["max"]],
  PLAN_TOO_MANY_ITEMS: ["PLAN_TOO_MANY_ITEMS", ["max"]],
  CUSTOM_MOMENT_LIMIT: ["CUSTOM_MOMENT_LIMIT", ["max"]],
  DEMO_PLAN_LIMIT: ["DEMO_PLAN_LIMIT", ["maxItems", "maxActivePlans"]],
  MOMENT_OUT_OF_PERIOD: ["MOMENT_OUT_OF_PERIOD", ["maxMonths"]],
};

/** Shared planner labels: locale, moment names, attention and notice text, errors. */
export function usePlannerText() {
  const root = useTranslations();
  const t = useTranslations("planner");
  const te = useTranslations("errors");
  const raw = useLocale();
  const locale: AppLocale = isLocale(raw) ? raw : DEFAULT_LOCALE;

  function momentName(occurrence: Pick<Occurrence, "nameKey" | "customName">): string {
    return occurrenceName(root, occurrence);
  }

  function attention(code: string | null | undefined): string {
    return t(attentionKey(code));
  }

  function notice(code: string): string {
    return t(noticeKey(code));
  }

  function error(payload: Pick<ActionErrorPayload, "code" | "details">): string {
    const base = localizeError(te, payload);
    const entry = PLANNER_DETAIL[payload.code];
    if (!entry) return base;
    const values: Record<string, number> = {};
    for (const name of entry[1]) {
      const value = payload.details?.[name];
      if (typeof value !== "number") return base;
      values[name] = value;
    }
    return `${base} ${te(`detail.${entry[0]}`, values)}`;
  }

  /** Moment name of a plan item from its occurrence id (`moment:date` or `cm-...:date`). */
  function itemMomentName(occurrenceId: string, customNames?: Record<string, string>): string {
    const momentId = occurrenceId.split(":")[0] ?? "";
    if (momentId.startsWith("cm-")) return customNames?.[momentId] ?? root("moments.custom.name");
    const key = `moments.${momentId}.name`;
    return root.has(key) ? root(key) : root("moments.custom.name");
  }

  function label(key: string, fallback: string): string {
    return root.has(key) ? root(key) : fallback;
  }

  return { t, root, locale, momentName, itemMomentName, attention, notice, error, label };
}

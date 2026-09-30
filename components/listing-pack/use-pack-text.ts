"use client";

import { useTranslations } from "next-intl";

import type { PackCard, PackCheck } from "@/lib/types/listing-pack";

type Translator = ReturnType<typeof useTranslations>;

/** True only for a leaf string message (never a namespace object). */
function isMessage(t: Translator, key: string | undefined): key is string {
  if (!key || !t.has(key)) return false;
  try {
    return typeof t.raw(key) === "string";
  } catch {
    return false;
  }
}

const RULE_KEY = /^[A-Z]+-\d+$/;
const COMPOSER_RULE = /^CMP(-[A-Z0-9]{1,10}){1,3}$/;

/** `CH-005` -> `channels.check.ch005` (008 check copy). */
function ruleNamespace(ruleId: string): string | null {
  return RULE_KEY.test(ruleId) ? `channels.check.${ruleId.replace("-", "").toLowerCase()}` : null;
}

/**
 * Localized text for the listing pack. Keys come from the pack (catalog
 * referenced i18n keys, FR-062); anything unknown falls back to generic
 * copy, never to raw service text.
 */
export function usePackText() {
  const t = useTranslations();

  function channelLabel(card: Pick<PackCard, "channelId" | "labelKey">): string {
    for (const key of [card.labelKey, `channels.label.${card.channelId}`, `studio.channels.${card.channelId}`]) {
      if (isMessage(t, key)) return t(key);
    }
    return card.channelId.replace(/_/g, " ");
  }

  /**
   * Plain-language line for a check. The api sends `channels.check.chNNN.seller`
   * for CH fails, `composer.finding.<CMP-ID>` for Composer findings and
   * `channels.check.status.<status>` otherwise; a bare status label reads
   * poorly as a title, so the rule's own title wins in that case.
   */
  function checkTitle(check: PackCheck): string {
    const ns = ruleNamespace(check.ruleId);
    const byRule = [
      ns ? `${ns}.title` : undefined,
      ns ? `${ns}.seller` : undefined,
      COMPOSER_RULE.test(check.ruleId) ? `composer.finding.${check.ruleId}` : undefined,
    ];
    const statusKey = check.messageKey.startsWith("channels.check.status.");
    const order = statusKey
      ? [...byRule, check.messageKey]
      : [check.messageKey, `${check.messageKey}.seller`, ...byRule];
    for (const key of order) {
      if (isMessage(t, key)) return t(key);
    }
    return t("findings.generic");
  }

  function checkFix(check: PackCheck): string | null {
    const ns = ruleNamespace(check.ruleId);
    const key = ns ? `${ns}.fix` : undefined;
    return isMessage(t, key) ? t(key) : null;
  }

  function checkStatus(check: PackCheck): string {
    const key = `channels.check.status.${check.status}`;
    return isMessage(t, key) ? t(key) : check.status;
  }

  function missingReason(reason: string | undefined): string {
    const key = `listingPack.missing.reason.${reason ?? ""}`;
    return isMessage(t, key) ? t(key) : t("listingPack.missing.reason.generic");
  }

  function retakeTip(card: PackCard): string {
    for (const key of [card.retakeTipKey, card.missingReason ? `channels.retake.${card.missingReason}` : undefined]) {
      if (isMessage(t, key)) return t(key);
    }
    return t("listingPack.missing.genericTip");
  }

  function cropLabel(cropId: string): string {
    const key = `channels.crop.${cropId}`;
    return isMessage(t, key) ? t(key) : cropId.replace(/_/g, " ");
  }

  /** Numbered upload steps from `channels.upload.<channelId>` (FR-052). */
  function guide(key: string | undefined): { title: string; steps: string[] } | null {
    if (!key || !t.has(`${key}.steps`)) return null;
    let raw: unknown;
    try {
      raw = t.raw(`${key}.steps`);
    } catch {
      return null;
    }
    if (!raw || typeof raw !== "object") return null;
    const steps = Object.entries(raw as Record<string, unknown>)
      .filter((entry): entry is [string, string] => typeof entry[1] === "string")
      .sort((a, b) => Number(a[0]) - Number(b[0]))
      .map(([, text]) => text);
    if (steps.length === 0) return null;
    return { title: isMessage(t, `${key}.title`) ? t(`${key}.title`) : "", steps };
  }

  return { t, channelLabel, checkTitle, checkFix, checkStatus, missingReason, retakeTip, cropLabel, guide };
}

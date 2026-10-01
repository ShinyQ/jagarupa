"use client";

import { useLocale, useTranslations } from "next-intl";

import { usePackText } from "@/components/listing-pack/use-pack-text";
import { revisionChipLabelKey } from "@/lib/approval/revision-chips";
import type { AuditPdfLabels } from "@/lib/audit/pdf";
import type { AuditViewContext } from "@/lib/audit/record-view";
import { formatDateTime, formatRupiah } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type { TitleParams } from "@/lib/types/approval";

/** Localized context for the audit record view and the PDF renderer. */
export function useAuditText(): AuditPdfLabels & { locale: "id" | "en"; title: (key?: string, params?: TitleParams) => string } {
  const tAll = useTranslations();
  const tAudit = useTranslations("audit");
  const { channelLabel } = usePackText();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;

  const ctx: AuditViewContext = {
    t: (key, values) => tAudit(key, values),
    dateTime: (iso) => formatDateTime(iso, locale),
    channelLabel: (channelId) => channelLabel({ channelId, labelKey: `channels.label.${channelId}` }),
    rupiah: formatRupiah,
    actionLabel: (action) => {
      const key = `approval.actions.${action}`;
      return tAll.has(key) ? tAll(key) : action;
    },
    chipLabel: (chip) => {
      const key = revisionChipLabelKey(chip);
      return key ? tAll(key) : chip;
    },
  };

  return {
    ...ctx,
    locale,
    message: (key) => (tAll.has(key) ? tAll(key) : null),
    title: (key, params) => {
      if (key && key.startsWith("approval.title.") && tAll.has(key)) {
        try {
          return tAll(key, params ?? {});
        } catch {
          // Missing ICU argument: use the generic title.
        }
      }
      return tAll("approval.title.fallback");
    },
  };
}

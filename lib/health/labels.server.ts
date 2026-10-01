import { getTranslations } from "next-intl/server";

import { formatDate } from "@/lib/i18n/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { FilterOption } from "@/lib/types/health";

type Translate = Awaited<ReturnType<typeof getTranslations>>;

const MESSAGE_KEY = /^[a-z][a-zA-Z0-9_.-]{2,127}$/;

/** Server-side label for a filter option: its `labelKey`, the api label, then the id. */
export function serverOptionLabel(
  t: Translate,
  options: FilterOption[] | undefined,
  id: string,
): string {
  const option = options?.find((o) => o.id === id);
  if (option?.labelKey && MESSAGE_KEY.test(option.labelKey) && t.has(option.labelKey)) {
    try {
      return t(option.labelKey);
    } catch {
      // Message needs arguments: use the api label.
    }
  }
  return option?.label ?? id;
}

/** Localized period line, e.g. `Periode: 6 Sep 2026 s.d. 5 Okt 2026`. */
export function periodLine(
  t: Translate,
  from: string,
  to: string,
  locale: AppLocale,
): string {
  return t("health.export.period", {
    from: formatDate(`${from}T00:00:00+07:00`, locale),
    to: formatDate(`${to}T00:00:00+07:00`, locale),
  });
}

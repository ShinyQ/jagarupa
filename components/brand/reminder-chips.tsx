import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { CalendarClock } from "lucide-react";

import type { RegulatedReminder } from "@/lib/actions/brand/brand.types";
import { formatDate } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Halal certificate renewal reminders from 30 days before expiry (FR-051). */
export async function ReminderChips({ reminders }: { reminders: RegulatedReminder[] }) {
  if (reminders.length === 0) return null;
  const t = await getTranslations("brand.reminder");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  return (
    <ul className="flex flex-wrap gap-2">
      {reminders.map((reminder) => (
        <li key={reminder.certId}>
          <Link
            href="/app/brand/regulated"
            className={cn(
              "inline-flex min-h-11 items-center gap-2 rounded-full px-4 py-2 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
              reminder.status === "expired"
                ? "bg-status-danger-bg text-status-danger-fg"
                : "bg-status-warning-bg text-status-warning-fg",
            )}
          >
            <CalendarClock aria-hidden strokeWidth={ICON_STROKE} className="size-4 shrink-0" />
            <span>
              {t(reminder.status, { date: formatDate(reminder.expiresAt, locale) })}
            </span>
            <span className="font-semibold underline">{t("open")}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

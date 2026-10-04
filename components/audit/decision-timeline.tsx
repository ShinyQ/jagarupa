"use client";

import { useLocale, useTranslations } from "next-intl";

import type { HistoryEntry } from "@/components/approval/request-history";
import { revisionChipLabelKey } from "@/lib/approval/revision-chips";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/**
 * Decision history of an audit record as a vertical timeline (who, role,
 * when, round, method, chips and notes). Same content and copy as the
 * approval panel's `RequestHistory`; the latest entry carries the clay dot.
 */
export function DecisionTimeline({
  entries,
  headingLevel = 2,
}: {
  entries: HistoryEntry[];
  headingLevel?: 2 | 3;
}) {
  const t = useTranslations();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const Heading = headingLevel === 2 ? "h2" : "h3";
  const actionLabel = (action: string) => {
    const key = `approval.actions.${action}`;
    return t.has(key) ? t(key) : action;
  };
  const chipLabel = (chip: string) => {
    const key = revisionChipLabelKey(chip);
    return key ? t(key) : chip;
  };

  return (
    <section className="flex flex-col gap-3">
      <Heading className="text-subtitle text-neutral-fg1">
        {t("approval.panel.history")}
      </Heading>
      {entries.length === 0 ? (
        <p className="text-caption text-neutral-fg3">
          {t("approval.history.empty")}
        </p>
      ) : (
        <ol className="flex flex-col">
          {entries.map((entry, index) => {
            const last = index === entries.length - 1;
            return (
              <li key={`${entry.at}-${index}`} className="flex gap-3">
                <span
                  aria-hidden
                  className="flex w-3 shrink-0 flex-col items-center"
                >
                  <span
                    className={cn(
                      "mt-1.5 size-3 shrink-0 rounded-full border-2",
                      last
                        ? "border-primary bg-primary"
                        : "border-neutral-stroke1 bg-card",
                    )}
                  />
                  {last ? null : (
                    <span className="mt-1 w-px flex-1 bg-neutral-stroke2" />
                  )}
                </span>
                <div
                  className={cn(
                    "flex min-w-0 flex-1 flex-col gap-1",
                    !last && "pb-5",
                  )}
                >
                  <p className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
                    <span className="text-body font-semibold text-neutral-fg1">
                      {actionLabel(entry.action)}
                    </span>
                    <time
                      dateTime={entry.at}
                      className="text-caption text-neutral-fg3 tabular-nums"
                    >
                      {formatDateTime(entry.at, locale)}
                    </time>
                  </p>
                  <p className="text-caption text-neutral-fg2">
                    {t("approval.history.actor", {
                      name: entry.demo
                        ? `${entry.actorName} (${t("audit.values.demo")})`
                        : entry.actorName,
                      role: t(`audit.roles.${entry.actorRole}`),
                      round: entry.round,
                    })}
                  </p>
                  {entry.method && t.has(`approval.method.${entry.method}`) ? (
                    <p className="text-caption text-neutral-fg1">
                      {t(`approval.method.${entry.method}`)}
                    </p>
                  ) : null}
                  {entry.reasonChips && entry.reasonChips.length > 0 ? (
                    <p className="flex flex-wrap gap-1.5">
                      {entry.reasonChips.map((chip) => (
                        <span
                          key={chip}
                          className="rounded-full bg-neutral-bg3 px-2.5 py-0.5 text-caption font-semibold text-neutral-fg2"
                        >
                          {chipLabel(chip)}
                        </span>
                      ))}
                    </p>
                  ) : null}
                  {entry.note ? (
                    <p className="text-caption text-neutral-fg1">
                      {entry.note}
                    </p>
                  ) : null}
                  {entry.comment ? (
                    <p className="text-caption text-neutral-fg1">
                      {entry.comment}
                    </p>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

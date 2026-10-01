"use client";

import { useLocale, useTranslations } from "next-intl";

import { revisionChipLabelKey } from "@/lib/approval/revision-chips";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

export type HistoryEntry = {
  action: string;
  actorName: string;
  actorRole: "owner" | "system";
  at: string;
  round: number;
  reasonChips?: string[];
  note?: string | null;
  comment?: string | null;
  demo?: boolean;
  /** approve_by_export: the download, ZIP or share action that was the approval. */
  method?: string | null;
};

/**
 * Decision history of a request (who, role, when, round, chips and notes).
 * Shared by the approval panel and the audit record view (FR-042).
 */
export function RequestHistory({
  entries,
  headingLevel = 3,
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
    <section className="flex flex-col gap-2">
      <Heading className="text-body font-semibold text-neutral-fg1">{t("approval.panel.history")}</Heading>
      {entries.length === 0 ? (
        <p className="text-caption text-neutral-fg3">{t("approval.history.empty")}</p>
      ) : (
        <ol className="flex flex-col divide-y divide-neutral-stroke2 rounded-md border border-neutral-stroke2">
          {entries.map((entry, index) => (
            <li key={`${entry.at}-${index}`} className="flex flex-col gap-1 p-3">
              <p className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <span className="text-body font-semibold text-neutral-fg1">{actionLabel(entry.action)}</span>
                <time dateTime={entry.at} className="text-caption text-neutral-fg3 tabular-nums">
                  {formatDateTime(entry.at, locale)}
                </time>
              </p>
              <p className="text-caption text-neutral-fg2">
                {t("approval.history.actor", {
                  name: entry.demo ? `${entry.actorName} (${t("audit.values.demo")})` : entry.actorName,
                  role: t(`audit.roles.${entry.actorRole}`),
                  round: entry.round,
                })}
              </p>
              {entry.method && t.has(`approval.method.${entry.method}`) ? (
                <p className="text-caption text-neutral-fg1">{t(`approval.method.${entry.method}`)}</p>
              ) : null}
              {entry.reasonChips && entry.reasonChips.length > 0 ? (
                <p className="text-caption text-neutral-fg1">{entry.reasonChips.map(chipLabel).join(", ")}</p>
              ) : null}
              {entry.note ? <p className="text-caption text-neutral-fg1">{entry.note}</p> : null}
              {entry.comment ? <p className="text-caption text-neutral-fg1">{entry.comment}</p> : null}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

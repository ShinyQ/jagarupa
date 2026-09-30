"use client";

import { BookOpen } from "lucide-react";
import { useTranslations } from "next-intl";

import { Popover } from "@/components/ui/popover";
import type { PlaybookCitation } from "@/lib/types/rules";

/**
 * One "Panduan JagaRupa" citation (FR-073): a numbered chip that opens the
 * section, rule ids and excerpt. Replaces `{{cite:N}}` markers in answers.
 */
export function PlaybookCitationChip({
  n,
  citation,
  align = "start",
}: {
  n: number;
  citation: PlaybookCitation;
  align?: "start" | "center" | "end";
}) {
  const t = useTranslations("playbook");
  const section = citation.section || t("citation.noSection");
  return (
    <Popover
      align={align}
      className="w-72 max-w-[calc(100vw-2rem)] p-3"
      trigger={
        <button
          type="button"
          aria-label={t("citation.open", { n, section })}
          className="mx-0.5 inline-flex h-6 min-w-6 items-center justify-center gap-1 rounded-sm border border-status-info-border bg-brand-subtle px-1.5 align-baseline font-mono text-caption text-brand-subtle-foreground focus-ring transition-colors duration-100 hover:border-primary active:bg-subtle-pressed"
        >
          {n}
        </button>
      }
    >
      <div className="flex flex-col gap-2 text-caption">
        <p className="flex items-center gap-1.5 font-semibold text-neutral-fg1">
          <BookOpen
            aria-hidden
            strokeWidth={1.5}
            className="size-4 shrink-0 text-brand-foreground"
          />
          {t("guide")}
        </p>
        <p className="text-body text-neutral-fg1">{section}</p>
        <blockquote className="border-l-2 border-neutral-stroke1 pl-2 text-neutral-fg2">
          {citation.excerpt}
        </blockquote>
        {citation.ruleIds.length > 0 ? (
          <p className="flex flex-wrap gap-1">
            <span className="sr-only">{t("citation.rules")}</span>
            {citation.ruleIds.map((ruleId) => (
              <span
                key={ruleId}
                className="rounded-sm border border-neutral-stroke2 px-1 font-mono text-neutral-fg2"
              >
                {ruleId}
              </span>
            ))}
          </p>
        ) : null}
        <p className="font-mono text-neutral-fg3">{citation.sourceFile}</p>
        {citation.playbookVersion ? (
          <p className="text-neutral-fg3">
            {t("citation.version", { version: citation.playbookVersion })}
          </p>
        ) : null}
      </div>
    </Popover>
  );
}

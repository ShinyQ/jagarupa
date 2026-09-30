"use client";

import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

import { type OverlayFinding, SEVERITY_TAG } from "./finding-overlay";
import { useCampaignText } from "./use-campaign-text";

export type ListedFinding = OverlayFinding & {
  fix?: "post" | "regenerate" | "rewrite" | "none";
  verified?: boolean;
};

/**
 * Numbered findings with severity, short Bahasa note from `findings.<ruleId>`
 * and the rule id (FR-060, US5 scenario 6). Numbers match the overlay marks.
 */
export function FindingsList({
  findings,
  className,
}: {
  findings: ListedFinding[];
  className?: string;
}) {
  const t = useTranslations("findings.ui");
  const { findingNote } = useCampaignText();
  return (
    <section className={cn("flex flex-col gap-2", className)} aria-label={t("title")}>
      <h3 className="text-body font-semibold text-neutral-fg1">{t("title")}</h3>
      {findings.length === 0 ? (
        <p className="text-caption text-neutral-fg3">{t("none")}</p>
      ) : (
        <ol className="flex flex-col gap-2">
          {findings.map((finding, index) => (
            <li
              key={`${finding.ruleId}-${index}`}
              className="flex items-start gap-2 rounded-sm border border-neutral-stroke2 bg-card px-2.5 py-2"
            >
              <span
                aria-hidden
                className={cn(
                  "mt-0.5 flex h-5 min-w-5 shrink-0 items-center justify-center rounded-[2px] px-1 font-mono text-caption font-semibold",
                  SEVERITY_TAG[finding.severity],
                )}
              >
                {index + 1}
              </span>
              <div className="flex min-w-0 flex-col gap-0.5">
                <p className="text-body text-neutral-fg1">
                  {findingNote(finding.ruleId, finding.messageKey, finding.params)}
                </p>
                <p className="flex flex-wrap gap-x-2 text-caption text-neutral-fg3">
                  <span className="font-semibold text-neutral-fg2">
                    {t(`severity.${finding.severity}`)}
                  </span>
                  <span className="font-mono">{t("ruleId", { ruleId: finding.ruleId })}</span>
                  {finding.fix ? <span>{t(`fix.${finding.fix}`)}</span> : null}
                  {finding.verified ? <span>{t("verified")}</span> : null}
                </p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

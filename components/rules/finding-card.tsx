"use client";

import { BookOpen, ChevronRight } from "lucide-react";

import { type BadgeColor, badgeVariants } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { DisplayFinding, RuleSeverity } from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import { AskRulesButton } from "./playbook-ask-provider";
import { PlaybookCitationChip } from "./playbook-citation-chip";
import { useRulesText } from "./use-rules-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export const SEVERITY_SURFACE: Record<RuleSeverity, string> = {
  BLOCKER: "border-status-danger-border bg-status-danger-bg",
  MAJOR: "border-status-warning-border bg-status-warning-bg",
  MINOR: "border-neutral-stroke2 bg-card",
  INFO: "border-status-info-border bg-status-info-bg",
};

export const SEVERITY_TEXT: Record<RuleSeverity, string> = {
  BLOCKER: "text-status-danger-fg",
  MAJOR: "text-status-warning-fg",
  MINOR: "text-neutral-fg2",
  INFO: "text-status-info-fg",
};

/** Plain-language severity pill tint: crimson must change, amber confirm. */
export const SEVERITY_BADGE: Record<RuleSeverity, BadgeColor> = {
  BLOCKER: "danger",
  MAJOR: "warning",
  MINOR: "neutral",
  INFO: "informative",
};

/** Severity as a tinted pill (text always present, never color alone). */
export function SeverityPill({
  severity,
  label,
  className,
}: {
  severity: RuleSeverity;
  label: string;
  className?: string;
}) {
  return (
    <span
      className={badgeVariants({
        appearance: "tint",
        color: SEVERITY_BADGE[severity],
        className,
      })}
    >
      {label}
    </span>
  );
}

/** Recorded (run) or pending (pre-check) confirmation shown on a MAJOR card. */
export type CardConfirmation = {
  reasonId: string;
  reasonText?: string;
  final: boolean;
};

function Evidence({
  finding,
  fieldLabel,
}: {
  finding: DisplayFinding;
  fieldLabel?: string | null;
}) {
  const { t } = useRulesText();
  const evidence = finding.evidence;
  return (
    <div className="flex flex-col gap-0.5 text-caption text-neutral-fg2">
      {fieldLabel ? (
        <span>{t("finding.field", { field: fieldLabel })}</span>
      ) : null}
      {evidence?.quote ? (
        <span>
          <span className="sr-only">{t("finding.quote")}: </span>
          <mark className="rounded-sm bg-status-warning-border/40 px-1 text-neutral-fg1">
            {evidence.quote}
          </mark>
        </span>
      ) : null}
      {evidence?.expected ? (
        <span>{t("finding.expected", { value: evidence.expected })}</span>
      ) : null}
      {evidence?.found ? (
        <span>{t("finding.found", { value: evidence.found })}</span>
      ) : null}
      {evidence?.missingField ? (
        <span>
          {t("finding.missingField", { field: evidence.missingField })}
        </span>
      ) : null}
    </div>
  );
}

/**
 * One rule's finding (FR-032 to FR-035, T031): rule id chip, the pack
 * explanation, highlighted quotes of every occurrence, the suggestion, the
 * advice label, a source disclosure, playbook citations, "Tanya aturan
 * tentang ini" and, for MAJOR findings, the confirm action.
 */
export function FindingCard({
  findings,
  fieldLabel,
  confirmation,
  onConfirm,
  confirmDisabled = false,
  className,
}: {
  /** Occurrences of the same rule; the first one carries the explanation. */
  findings: DisplayFinding[];
  fieldLabel?: (field: string) => string | null;
  confirmation?: CardConfirmation | null;
  onConfirm?: () => void;
  confirmDisabled?: boolean;
  className?: string;
}) {
  const { t, explanation, reasonLabel } = useRulesText();
  const first = findings[0];
  if (!first) return null;
  const severity = first.severity;
  const suggestion = findings.find((f) => f.suggestion)?.suggestion;
  const sources = [
    ...new Set(findings.flatMap((f) => f.sourceCitations ?? [])),
  ];
  const citations = findings
    .flatMap((f) => f.playbookCitations ?? [])
    .filter(
      (c, i, all) =>
        all.findIndex(
          (o) => o.refId === c.refId && o.sourceFile === c.sourceFile,
        ) === i,
    )
    .slice(0, 3);
  const llm = findings.some((f) => f.detector === "llm");
  const unverified = findings.some((f) => f.verified === false);
  const confirmable =
    severity === "MAJOR" && first.confirmable !== false && !!onConfirm;

  return (
    <article
      className={cn(
        "flex flex-col gap-3 rounded-lg border p-4",
        SEVERITY_SURFACE[severity],
        className,
      )}
    >
      <header className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <SeverityPill severity={severity} label={t(`severity.${severity}`)} />
        <span className="rounded-full border border-neutral-stroke2 bg-card px-2 py-0.5 font-mono text-caption text-neutral-fg2">
          {t("finding.ruleChip", { ruleId: first.ruleId })}
        </span>
        {findings.length > 1 ? (
          <span className="text-caption text-neutral-fg3">
            {t("groups.occurrences", { count: findings.length })}
          </span>
        ) : null}
      </header>

      <p className="text-body text-neutral-fg1">{explanation(first)}</p>

      <ul className="flex flex-col gap-1.5">
        {findings.map((finding, index) => (
          <li key={`${finding.fingerprint ?? finding.field}-${index}`}>
            <Evidence
              finding={finding}
              fieldLabel={fieldLabel?.(finding.field) ?? null}
            />
          </li>
        ))}
      </ul>

      {suggestion ? (
        <p className="text-body text-neutral-fg1">
          {t("finding.suggestion", { text: suggestion })}
        </p>
      ) : null}

      {unverified ? <AdviceLabel /> : null}

      {citations.length > 0 ? (
        <div className="flex flex-wrap items-center gap-1 text-caption text-neutral-fg2">
          <BookOpen
            aria-hidden
            strokeWidth={ICON_STROKE}
            className="size-4 text-brand-foreground"
          />
          <span>{t("finding.playbook")}</span>
          {citations.map((citation, index) => (
            <PlaybookCitationChip
              key={`${citation.refId}-${index}`}
              n={index + 1}
              citation={citation}
            />
          ))}
        </div>
      ) : null}

      <details className="group text-caption text-neutral-fg2">
        <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 rounded-md focus-ring hover:text-neutral-fg1 [&::-webkit-details-marker]:hidden">
          <ChevronRight
            aria-hidden
            strokeWidth={ICON_STROKE}
            className="size-4 transition-transform duration-150 ease-jr group-open:rotate-90 motion-reduce:transition-none"
          />
          {t("finding.source")}
        </summary>
        <div className="flex flex-col gap-0.5 pl-5">
          {sources.map((source) => (
            <span key={source}>{source}</span>
          ))}
          {first.packId && first.packVersion ? (
            <span className="font-mono">
              {t("finding.pack", {
                packId: first.packId,
                version: first.packVersion,
              })}
            </span>
          ) : null}
          {llm ? <span>{t("finding.llm")}</span> : null}
        </div>
      </details>

      {confirmation ? (
        <p className="flex flex-wrap gap-x-2 text-caption text-neutral-fg2">
          <span className="font-semibold text-status-success-fg">
            {t("finding.confirmed")}
          </span>
          <span>
            {t("finding.confirmedReason", {
              reason:
                confirmation.reasonText ?? reasonLabel(confirmation.reasonId),
            })}
          </span>
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {confirmable && !confirmation?.final ? (
          <Button
            type="button"
            variant={confirmation ? "outline" : "primary"}
            className="min-h-11"
            disabled={confirmDisabled}
            onClick={onConfirm}
          >
            {confirmation ? t("finding.changeReason") : t("finding.confirm")}
          </Button>
        ) : null}
        <AskRulesButton ruleId={first.ruleId} variant="subtle" />
      </div>
    </article>
  );
}

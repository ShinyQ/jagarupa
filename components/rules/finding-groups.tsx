"use client";

import type { ReactNode } from "react";

import {
  type DisplayFinding,
  type RuleSeverity,
  SEVERITY_ORDER,
} from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import {
  type CardConfirmation,
  FindingCard,
  SEVERITY_TEXT,
} from "./finding-card";
import { useRulesText } from "./use-rules-text";

export type RuleGroup = {
  ruleId: string;
  severity: RuleSeverity;
  findings: DisplayFinding[];
};

/** Findings grouped by severity (BLOCKER, MAJOR, MINOR, INFO), then by rule (FR-035). */
export function groupFindings(
  findings: DisplayFinding[],
): Array<{ severity: RuleSeverity; rules: RuleGroup[] }> {
  return SEVERITY_ORDER.map((severity) => {
    const byRule = new Map<string, DisplayFinding[]>();
    for (const finding of findings) {
      if (finding.severity !== severity) continue;
      byRule.set(finding.ruleId, [
        ...(byRule.get(finding.ruleId) ?? []),
        finding,
      ]);
    }
    return {
      severity,
      rules: [...byRule].map(([ruleId, items]) => ({
        ruleId,
        severity,
        findings: items,
      })),
    };
  }).filter((group) => group.rules.length > 0);
}

/**
 * Compliance summary of findings (T031): the advice label once at the top
 * (FR-034), then one section per severity with a hint and a card per rule.
 */
export function FindingGroups({
  findings,
  fieldLabel,
  confirmationFor,
  onConfirm,
  confirmDisabled = false,
  showAdvice = true,
  header,
  className,
}: {
  findings: DisplayFinding[];
  fieldLabel?: (field: string) => string | null;
  confirmationFor?: (group: RuleGroup) => CardConfirmation | null;
  onConfirm?: (group: RuleGroup) => void;
  confirmDisabled?: boolean;
  showAdvice?: boolean;
  header?: ReactNode;
  className?: string;
}) {
  const { t } = useRulesText();
  const groups = groupFindings(findings);
  if (groups.length === 0) return null;
  const unverified = findings.some((f) => f.verified === false);

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      {header}
      {showAdvice && unverified ? <AdviceLabel withHint /> : null}
      {groups.map(({ severity, rules }) => (
        <section
          key={severity}
          className="flex flex-col gap-2"
          aria-label={t(`groups.${severity}`)}
        >
          <div className="flex flex-col gap-0.5">
            <h3
              className={cn("text-body font-semibold", SEVERITY_TEXT[severity])}
            >
              {t(`groups.${severity}`)}
              <span className="ml-2 font-normal text-neutral-fg3">
                {t("groups.count", {
                  count: rules.reduce((n, r) => n + r.findings.length, 0),
                })}
              </span>
            </h3>
            <p className="text-caption text-neutral-fg3">
              {t(`groups.${severity}Hint`)}
            </p>
          </div>
          {rules.map((group) => (
            <FindingCard
              key={group.ruleId}
              findings={group.findings}
              fieldLabel={fieldLabel}
              confirmation={confirmationFor?.(group) ?? null}
              onConfirm={onConfirm ? () => onConfirm(group) : undefined}
              confirmDisabled={confirmDisabled}
            />
          ))}
        </section>
      ))}
    </div>
  );
}

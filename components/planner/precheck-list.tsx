"use client";

import { useTranslations } from "next-intl";

import { Checkbox } from "@/components/ui/checkbox";
import type { PlanItemFinding } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";

const SEVERITY_SURFACE = {
  BLOCKER: "border-status-danger-border bg-status-danger-bg",
  MAJOR: "border-status-warning-border bg-status-warning-bg",
  MINOR: "border-neutral-stroke2 bg-card",
} as const;

const SEVERITY_TEXT = {
  BLOCKER: "text-status-danger-fg",
  MAJOR: "text-status-warning-fg",
  MINOR: "text-neutral-fg2",
} as const;

/**
 * Per-item rules findings (FR-017): BLOCKER must be fixed, MAJOR needs an
 * explicit confirmation before the plan can be confirmed.
 */
export function PrecheckList({
  findings,
  confirmed,
  onConfirm,
  disabled,
}: {
  findings: PlanItemFinding[];
  confirmed: readonly string[];
  onConfirm?: (ruleId: string, checked: boolean) => void;
  disabled?: boolean;
}) {
  const { t } = usePlannerText();
  const tUi = useTranslations("findings.ui");
  const tClaims = useTranslations("studio.claims");
  if (findings.length === 0) return null;
  return (
    <div className="flex flex-col gap-2" aria-label={t("item.findings")}>
      {findings.map((finding) => (
        <div
          key={finding.ruleId}
          className={cn(
            "flex flex-col gap-1 rounded-sm border px-2.5 py-2 text-caption",
            SEVERITY_SURFACE[finding.severity],
          )}
        >
          <p className="flex flex-wrap items-center gap-x-2">
            <span className={cn("font-semibold", SEVERITY_TEXT[finding.severity])}>
              {tUi(`severity.${finding.severity}`)}
            </span>
            <span className="font-mono">{finding.ruleId}</span>
          </p>
          {finding.severity === "MAJOR" ? (
            <Checkbox
              className="min-h-11"
              checked={confirmed.includes(finding.ruleId)}
              disabled={disabled || !onConfirm}
              label={tClaims("confirm", { ruleId: finding.ruleId })}
              onChange={(e) => onConfirm?.(finding.ruleId, e.target.checked)}
            />
          ) : null}
        </div>
      ))}
    </div>
  );
}

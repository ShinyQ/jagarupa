"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { RotateCcw, ShieldCheck } from "lucide-react";
import { useTranslations } from "next-intl";

import type { ConfirmChoice } from "@/components/rules/confirm-major-sheet";
import type { RuleGroup } from "@/components/rules/finding-groups";
import { AskRulesButton } from "@/components/rules/playbook-ask-provider";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { localizeError } from "@/lib/i18n/error-message";
import type { PrecheckResult } from "@/lib/types/campaign";
import type { DisplayFinding, MajorConfirmation } from "@/lib/types/rules";

import { useBriefFieldLabel } from "./refusal-banner";

// Findings and the sheet load on first use only (seller first-load JS budget, FR-032).
const FindingGroups = dynamic(() =>
  import("@/components/rules/finding-groups").then((m) => m.FindingGroups),
);
const ConfirmMajorSheet = dynamic(() =>
  import("@/components/rules/confirm-major-sheet").then(
    (m) => m.ConfirmMajorSheet,
  ),
);

/** Stable key of a finding for its confirmation: the fingerprint, else rule and field (006 shape). */
export function findingKey(finding: DisplayFinding): string {
  return finding.fingerprint ?? `${finding.ruleId}:${finding.field}`;
}

const FIELD_ALIASES: Record<string, string> = {
  registrationDisplay: "showRegistration",
};

/**
 * Studio rules pre-check (008 US1, T032): runs 400 ms after the brief stops
 * changing, groups findings by severity and rule, blocks start on BLOCKER and
 * collects a reason for every MAJOR finding (sent as `majorConfirmations`).
 */
export function PrecheckPanel({
  precheck,
  checking,
  error,
  confirmations,
  onConfirm,
  onRetry,
  disabled = false,
}: {
  precheck: PrecheckResult | null;
  checking: boolean;
  error: ActionErrorPayload | null;
  confirmations: Record<string, MajorConfirmation>;
  onConfirm: (findings: DisplayFinding[], choice: ConfirmChoice) => void;
  onRetry: () => void;
  disabled?: boolean;
}) {
  const t = useTranslations("rules");
  const te = useTranslations("errors");
  const pathLabel = useBriefFieldLabel();
  const [sheet, setSheet] = useState<RuleGroup | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);

  const findings = precheck?.findings ?? [];
  const blockers = findings.filter((f) => f.severity === "BLOCKER").length;
  const majors = findings.filter((f) => f.severity === "MAJOR");
  const openMajors = majors.filter((f) => !confirmations[findingKey(f)]).length;

  function fieldLabel(field: string): string | null {
    const [top, ...rest] = field.split(/(?=[.[])/);
    return pathLabel([FIELD_ALIASES[top] ?? top, ...rest].join(""));
  }

  function confirmationFor(group: RuleGroup) {
    const entries = group.findings.map((f) => confirmations[findingKey(f)]);
    const first = entries[0];
    if (!first || entries.some((e) => !e)) return null;
    return {
      reasonId: first.reasonId,
      reasonText: first.reasonText,
      final: false,
    };
  }

  const status = checking
    ? t("precheck.checking")
    : precheck && findings.length === 0
      ? t("precheck.clean")
      : null;

  return (
    <section
      aria-labelledby="precheck-title"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-wrap items-start gap-2">
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2
            id="precheck-title"
            className="flex items-center gap-1.5 text-subtitle font-semibold text-neutral-fg1"
          >
            <ShieldCheck
              aria-hidden
              strokeWidth={1.5}
              className="size-5 text-brand-foreground"
            />
            {t("precheck.title")}
          </h2>
          {precheck?.packVersions?.length ? (
            <p className="text-caption text-neutral-fg3">
              {t("precheck.packs", { count: precheck.packVersions.length })}
            </p>
          ) : null}
        </div>
        <AskRulesButton variant="outline" />
      </div>

      <p
        className="text-caption text-neutral-fg2"
        role="status"
        aria-live="polite"
      >
        {status}
      </p>

      {error ? (
        <MessageBar
          intent="warning"
          actions={
            <Button type="button" size="sm" variant="outline" onClick={onRetry}>
              <RotateCcw aria-hidden />
              {t("precheck.retry")}
            </Button>
          }
        >
          {error.code === "RULES_UNAVAILABLE" ||
          error.code === "VALIDATION_ERROR"
            ? localizeError(te, error)
            : t("precheck.error")}
        </MessageBar>
      ) : null}

      {findings.length > 0 ? (
        <FindingGroups
          findings={findings}
          fieldLabel={fieldLabel}
          confirmationFor={confirmationFor}
          onConfirm={(group) => {
            setSheet(group);
            setSheetOpen(true);
          }}
          confirmDisabled={disabled}
          className={checking ? "opacity-70" : undefined}
        />
      ) : null}

      {blockers > 0 ? (
        <MessageBar intent="error">{t("precheck.blockerNote")}</MessageBar>
      ) : openMajors > 0 ? (
        <MessageBar intent="warning">
          {t("precheck.majorNote", { count: openMajors })}
        </MessageBar>
      ) : majors.length > 0 ? (
        <p className="text-caption text-status-success-fg">
          {t("precheck.allConfirmed")}
        </p>
      ) : null}

      {sheet ? (
        <ConfirmMajorSheet
          open={sheetOpen}
          onOpenChange={setSheetOpen}
          finding={sheet.findings[0] ?? null}
          initial={confirmationFor(sheet)}
          mode="precheck"
          onSubmit={(choice) => {
            onConfirm(sheet.findings, choice);
            setSheetOpen(false);
          }}
        />
      ) : null}
    </section>
  );
}

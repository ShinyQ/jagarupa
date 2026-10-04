"use client";

import { useId, useState } from "react";

import dynamic from "next/dynamic";

import {
  ChevronDown,
  Loader2,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useTranslations } from "next-intl";

import type { ConfirmChoice } from "@/components/rules/confirm-major-sheet";
import type { RuleGroup } from "@/components/rules/finding-groups";
import { AskRulesButton } from "@/components/rules/playbook-ask-provider";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { localizeError } from "@/lib/i18n/error-message";
import { cn } from "@/lib/utils";
import type { PrecheckResult } from "@/lib/types/campaign";
import type { DisplayFinding, MajorConfirmation } from "@/lib/types/rules";

import { findingKey } from "./finding-key";
import { useBriefFieldLabel } from "./refusal-banner";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// Findings and the sheet load on first use only (seller first-load JS budget, FR-032).
const FindingGroups = dynamic(() =>
  import("@/components/rules/finding-groups").then((m) => m.FindingGroups),
);
const ConfirmMajorSheet = dynamic(() =>
  import("@/components/rules/confirm-major-sheet").then(
    (m) => m.ConfirmMajorSheet,
  ),
);

export { findingKey };

const FIELD_ALIASES: Record<string, string> = {
  registrationDisplay: "showRegistration",
};

/**
 * Studio rules pre-check (008 US1, T032): runs 400 ms after the brief stops
 * changing, groups findings by severity and rule, blocks start on BLOCKER and
 * collects a reason for every MAJOR finding (sent as `majorConfirmations`).
 * 017 B4: collapsed to one status line (teal when clear, amber or crimson
 * with the count otherwise) with a details disclosure; the details open by
 * themselves while something blocks the start.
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
  const [detailsOpen, setDetailsOpen] = useState<boolean | null>(null);
  const detailsId = useId();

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

  const packs = precheck?.packVersions?.length ?? 0;
  const needsAction = blockers > 0 || openMajors > 0 || !!error;
  const open = detailsOpen ?? needsAction;
  const tone: "neutral" | "clear" | "review" | "blocked" =
    checking && !precheck
      ? "neutral"
      : blockers > 0
        ? "blocked"
        : openMajors > 0 || error
          ? "review"
          : precheck
            ? "clear"
            : "neutral";
  const summary = checking
    ? t("precheck.checking")
    : blockers > 0
      ? t("precheck.summaryBlocked", { count: blockers })
      : openMajors > 0
        ? t("precheck.summaryReview", { count: openMajors })
        : precheck
          ? findings.length > 0
            ? t("precheck.summaryNotes", { count: findings.length })
            : t("precheck.summaryClear", { count: packs })
          : error
            ? t("precheck.error")
            : t("precheck.title");
  const StatusIcon =
    checking && !precheck
      ? Loader2
      : tone === "blocked" || tone === "review"
        ? ShieldAlert
        : ShieldCheck;

  return (
    <section
      aria-labelledby="precheck-title"
      className={cn(
        "flex flex-col rounded-lg border bg-card",
        tone === "clear" && "border-status-success-border",
        tone === "review" && "border-status-warning-border",
        tone === "blocked" && "border-status-danger-border",
        tone === "neutral" && "border-neutral-stroke2",
      )}
    >
      <h2 id="precheck-title" className="sr-only">
        {t("precheck.title")}
      </h2>
      <div
        className={cn(
          "flex min-h-14 items-center gap-3 rounded-[inherit] px-4 py-2",
          tone === "clear" && "bg-status-success-bg text-status-success-fg",
          tone === "review" && "bg-status-warning-bg text-status-warning-fg",
          tone === "blocked" && "bg-status-danger-bg text-status-danger-fg",
          tone === "neutral" && "text-neutral-fg2",
          open && "rounded-b-none",
        )}
      >
        <StatusIcon
          aria-hidden
          strokeWidth={ICON_STROKE}
          className={cn(
            "size-5 shrink-0",
            checking && !precheck && "animate-spin motion-reduce:animate-none",
          )}
        />
        <p
          className="min-w-0 flex-1 text-body font-semibold"
          role="status"
          aria-live="polite"
        >
          {summary}
        </p>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={detailsId}
          onClick={() => setDetailsOpen(!open)}
          className="-mr-2 inline-flex min-h-11 shrink-0 items-center gap-1 rounded-md px-2 text-body font-semibold outline-hidden focus-ring hover:underline"
        >
          {t("precheck.details")}
          <ChevronDown
            aria-hidden
            strokeWidth={ICON_STROKE}
            className={cn(
              "size-4 transition-transform duration-150 ease-jr motion-reduce:transition-none",
              open && "rotate-180",
            )}
          />
        </button>
      </div>

      <div
        id={detailsId}
        hidden={!open}
        className="flex flex-col gap-3 border-t border-neutral-stroke2 p-4"
      >
        <div className="flex flex-wrap items-center gap-2">
          <p className="min-w-0 flex-1 text-caption text-neutral-fg3">
            {packs > 0
              ? t("precheck.packs", { count: packs })
              : t("precheck.title")}
          </p>
          <AskRulesButton variant="outline" />
        </div>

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

      </div>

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

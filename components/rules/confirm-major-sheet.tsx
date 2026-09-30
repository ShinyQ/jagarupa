"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { RadioGroup } from "@/components/ui/radio";
import { Textarea } from "@/components/ui/textarea";
import { ValidationMessage } from "@/components/ui/validation-message";
import {
  type DisplayFinding,
  OTHER_REASON_ID,
  REASON_TEXT_LIMITS,
} from "@/lib/types/rules";

import { AdviceLabel } from "./advice-label";
import { ResponsiveSheet } from "./responsive-sheet";
import { useRulesText } from "./use-rules-text";

export type ConfirmChoice = { reasonId: string; reasonText?: string };

/**
 * "Perlu konfirmasi" for a MAJOR finding (FR-047): the rule's pack reasons
 * plus "Lainnya" with 10 to 300 characters. Bottom sheet on the PWA, dialog
 * on wide screens. BLOCKER findings never reach this sheet.
 */
export function ConfirmMajorSheet({
  open,
  onOpenChange,
  finding,
  initial,
  mode,
  submitting = false,
  error,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  finding: DisplayFinding | null;
  initial?: ConfirmChoice | null;
  /** `precheck`: kept until run start; `run`: recorded now as final. */
  mode: "precheck" | "run";
  submitting?: boolean;
  error?: string | null;
  onSubmit: (choice: ConfirmChoice) => void;
}) {
  const { t, explanation, reasonLabel } = useRulesText();
  const [reasonId, setReasonId] = useState(initial?.reasonId ?? "");
  const [text, setText] = useState(initial?.reasonText ?? "");
  const [touched, setTouched] = useState(false);
  const [shownFor, setShownFor] = useState<string | null>(null);

  // Reset the form whenever the sheet opens for another finding.
  const key =
    open && finding
      ? `${finding.ruleId}:${finding.fingerprint ?? finding.field}`
      : null;
  if (key !== shownFor) {
    setShownFor(key);
    setReasonId(initial?.reasonId ?? "");
    setText(initial?.reasonText ?? "");
    setTouched(false);
  }

  if (!finding) return null;

  const reasonIds = (finding.confirmReasonIds ?? []).filter(
    (id) => id !== OTHER_REASON_ID,
  );
  const options = [
    ...reasonIds.map((id) => ({ value: id, label: reasonLabel(id) })),
    { value: OTHER_REASON_ID, label: t("confirm.other") },
  ];
  const textReasons = new Set([
    OTHER_REASON_ID,
    ...(finding.confirmReasonsRequiringText ?? []),
  ]);
  const needsText = reasonId !== "" && textReasons.has(reasonId);
  const trimmed = text.trim();
  const textError = !needsText
    ? null
    : trimmed.length < REASON_TEXT_LIMITS.min
      ? t("confirm.otherTooShort", { min: REASON_TEXT_LIMITS.min })
      : trimmed.length > REASON_TEXT_LIMITS.max
        ? t("confirm.otherTooLong", { max: REASON_TEXT_LIMITS.max })
        : null;
  const valid = reasonId !== "" && textError === null;

  function submit() {
    setTouched(true);
    if (!valid || submitting) return;
    onSubmit(needsText ? { reasonId, reasonText: trimmed } : { reasonId });
  }

  return (
    <ResponsiveSheet
      open={open}
      onOpenChange={onOpenChange}
      title={t("confirm.title")}
      description={t("confirm.description")}
      closeLabel={t("confirm.cancel")}
      footer={
        <>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            onClick={() => onOpenChange(false)}
          >
            {t("confirm.cancel")}
          </Button>
          <Button
            type="button"
            className="min-h-11"
            disabled={submitting || (touched && !valid)}
            onClick={submit}
          >
            {submitting ? t("confirm.submitting") : t("confirm.submit")}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4 pb-2">
        <div className="flex flex-col gap-1.5 rounded-sm border border-status-warning-border bg-status-warning-bg px-3 py-2">
          <span className="w-fit rounded-sm border border-neutral-stroke2 bg-card px-1.5 font-mono text-caption text-neutral-fg2">
            {t("finding.ruleChip", { ruleId: finding.ruleId })}
          </span>
          <p className="text-body text-neutral-fg1">{explanation(finding)}</p>
          {finding.evidence?.quote ? (
            <p className="text-caption text-neutral-fg2">
              <mark className="rounded-[2px] bg-status-warning-border/40 px-0.5 text-neutral-fg1">
                {finding.evidence.quote}
              </mark>
            </p>
          ) : null}
          {finding.verified === false ? <AdviceLabel /> : null}
        </div>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-body font-semibold text-neutral-fg1">
            {t("confirm.reasonLabel")}
          </legend>
          <RadioGroup
            name={`confirm-${finding.ruleId}`}
            options={options}
            value={reasonId}
            onChange={(value) => setReasonId(value)}
            className="[&>label]:min-h-11"
          />
        </fieldset>

        {needsText ? (
          <div className="flex flex-col gap-1">
            <label
              htmlFor="confirm-other-text"
              className="text-body font-semibold text-neutral-fg1"
            >
              {t("confirm.otherLabel")}
            </label>
            <Textarea
              id="confirm-other-text"
              value={text}
              maxLength={REASON_TEXT_LIMITS.max}
              placeholder={t("confirm.otherPlaceholder")}
              aria-invalid={touched && !!textError}
              onChange={(e) => setText(e.target.value)}
              onBlur={() => setTouched(true)}
            />
            <div className="flex items-start justify-between gap-2">
              {touched && textError ? (
                <ValidationMessage message={textError} />
              ) : (
                <span />
              )}
              <span className="shrink-0 text-caption text-neutral-fg3 tabular-nums">
                {t("confirm.otherCounter", {
                  count: trimmed.length,
                  max: REASON_TEXT_LIMITS.max,
                })}
              </span>
            </div>
          </div>
        ) : null}

        {touched && reasonId === "" ? (
          <ValidationMessage message={t("confirm.reasonRequired")} />
        ) : null}
        <p className="text-caption text-neutral-fg3">
          {mode === "run" ? t("confirm.final") : t("confirm.pendingNote")}
        </p>
        {error ? <MessageBar intent="error">{error}</MessageBar> : null}
      </div>
    </ResponsiveSheet>
  );
}

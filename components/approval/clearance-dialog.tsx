"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { useCampaignText } from "@/components/campaign/use-campaign-text";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { RadioGroup } from "@/components/ui/radio";
import { TextArea } from "@/components/ui/textarea";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { confirmFinding } from "@/lib/actions/approval/approval.actions";
import { confirmationReasonIds, OTHER_REASON_ID } from "@/lib/approval/revision-chips";
import { localizeError } from "@/lib/i18n/error-message";
import { APPROVAL_LIMITS, type ApprovalRequest, type OpenItem } from "@/lib/types/approval";

const { minLength, maxLength } = APPROVAL_LIMITS.reasonText;

/**
 * Owner confirmation of an open MAJOR finding (FR-013): a reason from the
 * list, or "lainnya" with 10 to 300 characters, through the 008 service.
 */
export function ClearanceDialog({
  approvalId,
  item,
  onOpenChange,
  onConfirmed,
  onError,
}: {
  approvalId: string;
  item: OpenItem | null;
  onOpenChange: (open: boolean) => void;
  onConfirmed: (updated: ApprovalRequest) => void;
  /** Called for errors that need the view reloaded (stale or conflicting state). */
  onError: (error: ActionErrorPayload) => void;
}) {
  const t = useTranslations("approval.clearance");
  const te = useTranslations("errors");
  const { findingNote } = useCampaignText();
  const textId = useId();
  const reasons = confirmationReasonIds(item?.ruleId);
  const [reasonId, setReasonId] = useState<string>(reasons[0]);
  const [text, setText] = useState("");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const needsText = reasonId === OTHER_REASON_ID;
  const length = text.trim().length;
  const textValid = !needsText || (length >= minLength && length <= maxLength);

  function reset(open: boolean) {
    if (!open) {
      setReasonId(reasons[0]);
      setText("");
      setError(null);
    }
    onOpenChange(open);
  }

  function submit() {
    if (!item?.findingFingerprint || !item.ruleId || !textValid) return;
    setError(null);
    startTransition(async () => {
      const result = await confirmFinding(approvalId, {
        kind: "confirm",
        findingFingerprint: item.findingFingerprint as string,
        ruleId: item.ruleId as string,
        reasonId,
        ...(needsText ? { reasonText: text.trim() } : {}),
      });
      if (result.ok) {
        reset(false);
        onConfirmed(result.data);
        return;
      }
      if (result.error.code === "FINDING_NOT_OPEN" || result.error.code === "APPROVAL_CONFLICT") {
        reset(false);
        onError(result.error);
        return;
      }
      setError(result.error);
    });
  }

  return (
    <Dialog open={item !== null} onOpenChange={reset}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>
            {item?.ruleId ? findingNote(item.ruleId, item.messageKey) : null}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-3">
          <p className="text-caption text-neutral-fg2">{t("body")}</p>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-body font-semibold text-neutral-fg1">{t("reason")}</legend>
            <RadioGroup
              name="clearance-reason"
              value={reasonId}
              onChange={setReasonId}
              options={reasons.map((id) => ({ value: id, label: t(`reasons.${id}`) }))}
            />
          </fieldset>
          {needsText ? (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={textId}>{t("reasonOther")}</Label>
              <TextArea
                id={textId}
                value={text}
                maxLength={maxLength}
                onChange={(e) => setText(e.target.value)}
                aria-invalid={length > 0 && !textValid}
              />
              <p className="text-caption text-neutral-fg3 tabular-nums">
                {t("count", { count: length, max: maxLength })}
              </p>
            </div>
          ) : null}
          {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => reset(false)}>
            {t("cancel")}
          </Button>
          <Button type="button" className="min-h-11" disabled={pending || !textValid} onClick={submit}>
            {pending ? t("submitting") : t("submit")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

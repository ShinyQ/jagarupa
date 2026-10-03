"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { TextArea } from "@/components/ui/textarea";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { REVISION_CHIPS, revisionNeedsNote } from "@/lib/approval/revision-chips";
import { localizeError } from "@/lib/i18n/error-message";
import { APPROVAL_LIMITS } from "@/lib/types/approval";
import { cn } from "@/lib/utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

const NOTE_MAX = APPROVAL_LIMITS.note.maxLength;

export type RevisePayload = { reasonChips: string[]; note?: string };

/**
 * "Revisi" sheet (FR-014): at least one reason chip, "lainnya" needs a note,
 * optional note up to 200 characters. The parent submits the decision and
 * navigates to the prefilled Studio.
 */
export function ReviseSheet({
  open,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: RevisePayload) => Promise<ActionErrorPayload | null>;
}) {
  const t = useTranslations("approval.revise");
  const tAll = useTranslations();
  const te = useTranslations("errors");
  const noteId = useId();
  const [chips, setChips] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const trimmed = note.trim();
  const noteRequired = revisionNeedsNote(chips);
  const chipsMissing = chips.length === 0;
  const noteMissing = noteRequired && trimmed.length === 0;
  const valid = !chipsMissing && !noteMissing && trimmed.length <= NOTE_MAX;

  function toggle(id: string) {
    setChips((current) => (current.includes(id) ? current.filter((c) => c !== id) : [...current, id]));
  }

  function submit() {
    setTouched(true);
    if (!valid) return;
    setError(null);
    startTransition(async () => {
      const failure = await onSubmit({ reasonChips: chips, ...(trimmed ? { note: trimmed } : {}) });
      if (failure) setError(failure);
    });
  }

  return (
    <Drawer open={open} onOpenChange={onOpenChange}>
      <DrawerContent size="md">
        <DrawerHeader closeLabel={t("cancel")}>
          <DrawerTitle className="whitespace-normal">{t("title")}</DrawerTitle>
          <DrawerDescription>{t("description")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-4">
          <div role="group" aria-label={t("chipsLabel")} className="flex flex-col gap-2">
            <p className="text-body font-semibold text-neutral-fg1">{t("chipsLabel")}</p>
            <div className="flex flex-wrap gap-2">
              {REVISION_CHIPS.map((chip) => {
                const on = chips.includes(chip.id);
                return (
                  <button
                    key={chip.id}
                    type="button"
                    aria-pressed={on}
                    disabled={pending}
                    onClick={() => toggle(chip.id)}
                    className={cn(
                      "inline-flex min-h-11 items-center gap-1.5 rounded-full border px-4 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none disabled:cursor-not-allowed disabled:text-neutral-fg3",
                      on
                        ? "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground"
                        : "border-transparent bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5",
                    )}
                  >
                    {on ? <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-4" /> : null}
                    {tAll(chip.labelKey)}
                  </button>
                );
              })}
            </div>
            {touched && chipsMissing ? (
              <p role="alert" className="text-caption text-status-danger-fg">
                {t("chipRequired")}
              </p>
            ) : null}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={noteId}>{t("note")}</Label>
            <TextArea
              id={noteId}
              value={note}
              maxLength={NOTE_MAX}
              disabled={pending}
              onChange={(e) => setNote(e.target.value)}
              aria-invalid={touched && noteMissing}
            />
            <p className="text-caption text-neutral-fg3 tabular-nums">
              {t("noteCount", { count: trimmed.length, max: NOTE_MAX })}
            </p>
            {touched && noteMissing ? (
              <p role="alert" className="text-caption text-status-danger-fg">
                {t("noteRequired")}
              </p>
            ) : null}
          </div>
          {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
        </DrawerBody>
        <DrawerFooter>
          <Button type="button" className="min-h-11 flex-1 sm:flex-none" disabled={pending} onClick={submit}>
            {pending ? t("submitting") : t("submit")}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="min-h-11 flex-1 sm:flex-none"
            disabled={pending}
            onClick={() => onOpenChange(false)}
          >
            {t("cancel")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}

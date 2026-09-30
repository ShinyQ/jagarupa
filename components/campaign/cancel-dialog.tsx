"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { CircleStop } from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { cancelRun } from "@/lib/actions/runs/runs.actions";
import { localizeError } from "@/lib/i18n/error-message";

/**
 * "Batalkan" with a confirmation (FR-063, US5 scenario 3). The api stops new
 * model and image calls, settles completed operations and refunds the rest.
 */
export function CancelDialog({ runId }: { runId: string }) {
  const t = useTranslations("studio.run");
  const te = useTranslations("errors");
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function confirm() {
    setError(null);
    startTransition(async () => {
      const result = await cancelRun(runId);
      if (!result.ok) setError(result.error);
      setOpen(false);
    });
  }

  return (
    <div className="flex flex-col gap-2">
      <AlertDialog open={open} onOpenChange={setOpen}>
        <AlertDialogTrigger asChild>
          <Button type="button" variant="outline" className="min-h-11" disabled={pending}>
            <CircleStop aria-hidden />
            {pending ? t("cancelling") : t("cancel")}
          </Button>
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("cancelTitle")}</AlertDialogTitle>
            <AlertDialogDescription>{t("cancelBody")}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className="min-h-11">{t("cancelKeep")}</AlertDialogCancel>
            <AlertDialogAction
              className="min-h-11"
              onClick={(e) => {
                e.preventDefault();
                confirm();
              }}
            >
              {t("cancelConfirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
    </div>
  );
}

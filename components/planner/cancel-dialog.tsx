"use client";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

import { usePlannerText } from "./use-planner-text";

type ControlledProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
};

/** Controlled confirmation used by the planner (loaded on demand to keep first-load JS small). */
export function ConfirmDialog({
  open,
  onOpenChange,
  onConfirm,
  title,
  body,
  confirmLabel,
}: ControlledProps & { title: string; body: string; confirmLabel: string }) {
  const { t } = usePlannerText();
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{body}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel className="min-h-11">{t("common.keep")}</AlertDialogCancel>
          <AlertDialogAction
            className="min-h-11"
            onClick={() => {
              onOpenChange(false);
              onConfirm();
            }}
          >
            {confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

/** "Batalkan rencana" confirmation (US6, T066). */
export function PlanCancelDialog(props: ControlledProps) {
  const { t } = usePlannerText();
  return (
    <ConfirmDialog {...props} title={t("cancel.title")} body={t("cancel.body")} confirmLabel={t("cancel.confirm")} />
  );
}

/** "Batalkan item" confirmation (US6, T066). */
export function ItemCancelDialog({ name, ...props }: ControlledProps & { name: string }) {
  const { t } = usePlannerText();
  return (
    <ConfirmDialog
      {...props}
      title={t("item.cancelTitle")}
      body={`${name} ${t("item.cancelBody")}`}
      confirmLabel={t("item.cancelConfirm")}
    />
  );
}

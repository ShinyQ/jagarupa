"use client";

import { useTranslations } from "next-intl";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";

/** Rollback confirmation (FR-040); loaded on demand to keep Radix out of first load. */
export default function RollbackDialog({
  version,
  pending,
  onConfirm,
  onClose,
}: {
  version: number;
  pending: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const t = useTranslations("brand.history");
  const tb = useTranslations("brand");
  return (
    <AlertDialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("rollbackTitle", { version })}</AlertDialogTitle>
          <AlertDialogDescription>{t("rollbackBody", { version })}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel className="min-h-11">{tb("cancel")}</AlertDialogCancel>
          <Button
            type="button"
            variant="primary"
            className="min-h-11"
            disabled={pending}
            onClick={onConfirm}
          >
            {pending ? tb("saving") : t("rollbackConfirm")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

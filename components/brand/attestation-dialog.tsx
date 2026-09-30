"use client";

import { useState } from "react";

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
import { Checkbox } from "@/components/ui/checkbox";

/** Seller attestation required on every regulated save (FR-050), text `brand.regulated.attest.v1`. */
export default function AttestationDialog({
  pending,
  onConfirm,
  onClose,
}: {
  pending: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const t = useTranslations("brand.regulated");
  const tb = useTranslations("brand");
  const [checked, setChecked] = useState(false);
  return (
    <AlertDialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("attestTitle")}</AlertDialogTitle>
          <AlertDialogDescription>{t("advice")}</AlertDialogDescription>
        </AlertDialogHeader>
        <Checkbox
          label={t("attest.v1")}
          checked={checked}
          onChange={(e) => setChecked(e.target.checked)}
        />
        <AlertDialogFooter>
          <AlertDialogCancel className="min-h-11">{tb("cancel")}</AlertDialogCancel>
          <Button
            type="button"
            variant="primary"
            className="min-h-11"
            disabled={!checked || pending}
            onClick={onConfirm}
          >
            {pending ? t("saving") : t("attestConfirm")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

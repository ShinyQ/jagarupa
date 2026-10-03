"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

import { StickyBar } from "./sticky-bar";

/** Sticky "Pakai Brand Kit ini" bar, reachable without long scrolling (FR-031, FR-037). */
export function ConfirmBar({
  disabled,
  pending,
  blocked,
  onConfirm,
  onDiscard,
}: {
  disabled: boolean;
  pending: boolean;
  blocked: boolean;
  onConfirm: () => void;
  onDiscard: () => void;
}) {
  const t = useTranslations("brand.review");
  return (
    <StickyBar>
      {blocked ? (
        <p className="mb-2 text-caption font-semibold text-status-danger-fg">
          {t("confirmBlocked")}
        </p>
      ) : null}
      <div className="flex items-center gap-2 md:justify-end">
        <Button
          type="button"
          variant="subtle"
          size="lg"
          className="shrink-0"
          disabled={pending}
          onClick={onDiscard}
        >
          {t("discard")}
        </Button>
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="min-w-0 flex-1 md:flex-none"
          disabled={disabled || pending}
          onClick={onConfirm}
        >
          {pending ? t("confirming") : t("confirm")}
        </Button>
      </div>
    </StickyBar>
  );
}

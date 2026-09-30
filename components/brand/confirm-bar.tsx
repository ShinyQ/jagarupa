"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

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
    <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 border-t border-neutral-stroke2 bg-card px-4 py-3 md:bottom-0 md:mx-0 md:rounded-lg md:border">
      {blocked ? (
        <p className="mb-2 text-caption text-status-danger-fg">{t("confirmBlocked")}</p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="min-h-12 flex-1 md:flex-none"
          disabled={disabled || pending}
          onClick={onConfirm}
        >
          {pending ? t("confirming") : t("confirm")}
        </Button>
        <Button
          type="button"
          variant="subtle"
          size="lg"
          className="min-h-12"
          disabled={pending}
          onClick={onDiscard}
        >
          {t("discard")}
        </Button>
      </div>
    </div>
  );
}

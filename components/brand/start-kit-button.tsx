"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

/** Start action with the run cost shown up front: 0 credits, "Gratis" (FR-006). */
export function StartKitButton({
  disabled,
  pending,
  onStart,
}: {
  disabled: boolean;
  pending: boolean;
  onStart: () => void;
}) {
  const t = useTranslations("brand.setup");
  return (
    <div className="flex items-center gap-3 md:justify-end">
      <span className="flex shrink-0 flex-col items-start gap-0.5 sm:flex-row sm:items-center sm:gap-2">
        <Badge appearance="tint" color="success" size="lg">
          {t("free")}
        </Badge>
        <span className="text-caption text-neutral-fg2">{t("freeHint")}</span>
      </span>
      <Button
        type="button"
        variant="primary"
        size="lg"
        className="min-w-0 flex-1 md:flex-none"
        disabled={disabled || pending}
        onClick={onStart}
      >
        {pending ? t("starting") : t("start")}
      </Button>
    </div>
  );
}

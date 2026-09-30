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
    <div className="flex flex-wrap items-center gap-3">
      <Button
        type="button"
        variant="primary"
        size="lg"
        className="min-h-12 flex-1 sm:flex-none"
        disabled={disabled || pending}
        onClick={onStart}
      >
        {pending ? t("starting") : t("start")}
      </Button>
      <span className="inline-flex items-center gap-2">
        <Badge appearance="tint" color="brand" size="lg">
          {t("free")}
        </Badge>
        <span className="text-caption text-neutral-fg2">{t("freeHint")}</span>
      </span>
    </div>
  );
}

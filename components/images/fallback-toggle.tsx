"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import { Switch } from "@/components/ui/switch";

/** "Ganti mesin otomatis" switch, pre-filled from the tenant setting (FR-011, FR-014). */
export function FallbackToggle({
  checked,
  onCheckedChange,
  disabled = false,
}: {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("images.fallback");
  const hintId = useId();
  return (
    <div className="flex flex-col gap-1">
      <Switch
        className="min-h-11"
        label={t("label")}
        checked={checked}
        disabled={disabled}
        aria-describedby={hintId}
        onChange={(e) => onCheckedChange(e.target.checked)}
      />
      <p id={hintId} className="text-caption text-neutral-fg3">
        {t("hint")}
      </p>
    </div>
  );
}

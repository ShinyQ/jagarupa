"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import { Input } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import { HEX_PATTERN } from "@/lib/actions/brand/brand.types";

/** Native color picker plus a #RRGGBB field (no extra dependency). */
export function CustomColorField({
  value,
  onChange,
}: {
  value: string;
  onChange: (hex: string) => void;
}) {
  const t = useTranslations("brand.palette");
  const id = useId();
  const valid = HEX_PATTERN.test(value);
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={`${id}-hex`} className="text-body font-semibold text-neutral-fg1">
        {t("customHex")}
      </label>
      <div className="flex items-center gap-2">
        <input
          type="color"
          aria-label={t("customPicker")}
          value={valid ? value.toLowerCase() : "#000000"}
          onChange={(e) => onChange(e.target.value.toUpperCase())}
          className="h-11 w-14 shrink-0 cursor-pointer rounded-md border border-neutral-stroke1 bg-card p-1 focus-ring"
        />
        <Input
          id={`${id}-hex`}
          value={value}
          maxLength={7}
          inputMode="text"
          autoCapitalize="characters"
          spellCheck={false}
          aria-invalid={value.length > 0 && !valid}
          aria-describedby={`${id}-hint`}
          onChange={(e) => {
            const raw = e.target.value.trim().toUpperCase();
            onChange(raw.startsWith("#") || raw === "" ? raw : `#${raw}`);
          }}
          className="h-11 font-mono"
        />
      </div>
      <p id={`${id}-hint`} className="text-caption text-neutral-fg2">
        {t("customHint")}
      </p>
      {value.length > 0 && !valid ? <ValidationMessage message={t("customInvalid")} /> : null}
    </div>
  );
}

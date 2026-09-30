"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import { Plus, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { FieldShell } from "./form-bits";

/**
 * Bounded list of short texts (facts, claims): at most `maxItems` entries of
 * `maxLength` characters each (FR-001). There is no free scene prompt.
 */
export function TextListField({
  namespace,
  items,
  onChange,
  maxItems,
  maxLength,
  required = false,
  disabled = false,
  error,
  renderAfterItem,
}: {
  namespace: "studio.facts" | "studio.claims";
  items: string[];
  onChange: (next: string[]) => void;
  maxItems: number;
  maxLength: number;
  required?: boolean;
  disabled?: boolean;
  error?: string | null;
  renderAfterItem?: (index: number) => React.ReactNode;
}) {
  const t = useTranslations(namespace);
  const tStudio = useTranslations("studio");
  const baseId = useId();
  const rows = items.length === 0 ? [""] : items;

  function update(index: number, text: string) {
    const next = [...rows];
    next[index] = text.slice(0, maxLength);
    onChange(next);
  }

  function remove(index: number) {
    onChange(rows.filter((_, i) => i !== index));
  }

  return (
    <FieldShell
      htmlFor={`${baseId}-0`}
      label={t("label")}
      hint={t("hint")}
      required={required}
      error={error}
      counter={tStudio("counter", {
        count: items.filter((i) => i.trim()).length,
        max: maxItems,
      })}
    >
      <ol className="flex flex-col gap-2">
        {rows.map((text, index) => (
          <li key={index} className="flex flex-col gap-1">
            <div className="flex items-center gap-2">
              <Input
                id={`${baseId}-${index}`}
                value={text}
                maxLength={maxLength}
                placeholder={t("placeholder")}
                aria-label={t("item", { n: index + 1 })}
                disabled={disabled}
                onChange={(e) => update(index, e.target.value)}
                className="h-11 flex-1"
              />
              {rows.length > 1 || text ? (
                <Button
                  type="button"
                  variant="subtle"
                  size="icon-lg"
                  aria-label={t("remove", { n: index + 1 })}
                  disabled={disabled}
                  onClick={() => remove(index)}
                  className="size-11"
                >
                  <X aria-hidden />
                </Button>
              ) : null}
            </div>
            {renderAfterItem?.(index)}
          </li>
        ))}
      </ol>
      {rows.length < maxItems ? (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 self-start"
          disabled={disabled || rows.some((r) => !r.trim())}
          onClick={() => onChange([...rows, ""])}
        >
          <Plus aria-hidden />
          {t("add")}
        </Button>
      ) : null}
    </FieldShell>
  );
}

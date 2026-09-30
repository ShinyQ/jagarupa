"use client";

import { useTranslations } from "next-intl";

import { Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, inputClassName } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import {
  REGISTRATION_TYPES,
  type RegistrationType,
} from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

import type { ProductOption, RegDraft } from "./regulated-types";

/** One product registration (PIRT, BPOM MD, ML or NA) with an inline format hint (FR-048, FR-049). */
export function RegistrationRow({
  index,
  reg,
  products,
  errors,
  onChange,
  onRemove,
}: {
  index: number;
  reg: RegDraft;
  products: ProductOption[];
  errors: Record<string, string>;
  onChange: (next: RegDraft) => void;
  onRemove: () => void;
}) {
  const t = useTranslations("brand.regulated");
  const base = `registrations.${index}`;
  const id = `reg-${reg.key}`;
  const err = (field: string) => errors[`${base}.${field}`];

  return (
    <li className="flex flex-col gap-3 rounded-md border border-neutral-stroke2 bg-card p-3 sm:flex-row sm:items-start">
      <div className="flex flex-1 flex-col gap-1">
        <label htmlFor={`${id}-product`} className="text-caption font-semibold text-neutral-fg1">
          {t("product")}
        </label>
        <select
          id={`${id}-product`}
          className={cn(inputClassName, "h-11")}
          value={reg.skuClusterId}
          aria-invalid={!!err("skuClusterId")}
          onChange={(e) => onChange({ ...reg, skuClusterId: e.target.value })}
        >
          <option value="">{t("selectProduct")}</option>
          {products.map((product) => (
            <option key={product.id} value={product.id}>
              {product.name}
            </option>
          ))}
        </select>
        {err("skuClusterId") ? <ValidationMessage message={err("skuClusterId")} /> : null}
      </div>
      <div className="flex flex-col gap-1 sm:w-36">
        <label htmlFor={`${id}-type`} className="text-caption font-semibold text-neutral-fg1">
          {t("type.label")}
        </label>
        <select
          id={`${id}-type`}
          className={cn(inputClassName, "h-11")}
          value={reg.type}
          onChange={(e) => onChange({ ...reg, type: e.target.value as RegistrationType })}
        >
          {REGISTRATION_TYPES.map((type) => (
            <option key={type} value={type}>
              {t(`type.${type}`)}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-1 flex-col gap-1">
        <label htmlFor={`${id}-number`} className="text-caption font-semibold text-neutral-fg1">
          {t("number")}
        </label>
        <Input
          id={`${id}-number`}
          value={reg.number}
          maxLength={40}
          spellCheck={false}
          aria-invalid={!!err("number")}
          aria-describedby={`${id}-hint`}
          onChange={(e) => onChange({ ...reg, number: e.target.value })}
          className="h-11 font-mono"
        />
        <p id={`${id}-hint`} className="text-caption text-neutral-fg2">
          {t(`hint.${reg.type}`)}
        </p>
        {err("number") ? <ValidationMessage message={err("number")} /> : null}
      </div>
      <Button
        type="button"
        variant="subtle"
        className="min-h-11 self-end sm:mt-5 sm:self-start"
        aria-label={t("removeRegistration")}
        onClick={onRemove}
      >
        <Trash2 aria-hidden />
      </Button>
    </li>
  );
}

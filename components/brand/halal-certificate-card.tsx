"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Trash2 } from "lucide-react";

import { AssetThumb } from "@/components/library/asset-thumb";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input, inputClassName } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import type { HalalIssuer } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

import type { CertDraft, PhotoOption, ProductOption } from "./regulated-types";

function tomorrow(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

/** One halal certificate: number, issuer, dates, covered products, optional photo (FR-048). */
export function HalalCertificateCard({
  index,
  cert,
  products,
  photos,
  errors,
  onChange,
  onRemove,
}: {
  index: number;
  cert: CertDraft;
  products: ProductOption[];
  photos: PhotoOption[];
  errors: Record<string, string>;
  onChange: (next: CertDraft) => void;
  onRemove: () => void;
}) {
  const t = useTranslations("brand.regulated");
  const [pickPhoto, setPickPhoto] = useState(false);
  const base = `halalCertificates.${index}`;
  const id = `cert-${cert.key}`;
  const err = (field: string) => errors[`${base}.${field}`];
  const set = <K extends keyof CertDraft>(key: K, value: CertDraft[K]) =>
    onChange({ ...cert, [key]: value });
  const photo = photos.find((p) => p.id === cert.photoAssetId);

  return (
    <Card className="flex flex-col gap-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-body font-semibold text-neutral-fg1">
            {t("certTitle", { n: index + 1 })}
          </h3>
          {cert.status ? (
            <Badge
              appearance="tint"
              color={
                cert.status === "valid"
                  ? "success"
                  : cert.status === "expiring"
                    ? "warning"
                    : "danger"
              }
              size="sm"
            >
              {t(`status.${cert.status}`)}
            </Badge>
          ) : null}
        </div>
        <Button type="button" variant="subtle" className="min-h-11" onClick={onRemove}>
          <Trash2 aria-hidden />
          {t("removeCertificate")}
        </Button>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-number`} className="text-body font-semibold text-neutral-fg1">
          {t("certNumber")}
        </label>
        <Input
          id={`${id}-number`}
          value={cert.number}
          maxLength={40}
          autoCapitalize="characters"
          spellCheck={false}
          aria-invalid={!!err("number")}
          aria-describedby={`${id}-number-hint`}
          onChange={(e) => set("number", e.target.value.toUpperCase())}
          className="h-11 font-mono"
        />
        <p id={`${id}-number-hint`} className="text-caption text-neutral-fg2">
          {t("certNumberHint")}
        </p>
        {err("number") ? <ValidationMessage message={err("number")} /> : null}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-issuer`} className="text-body font-semibold text-neutral-fg1">
            {t("issuer")}
          </label>
          <select
            id={`${id}-issuer`}
            className={cn(inputClassName, "h-11")}
            value={cert.issuer}
            onChange={(e) => set("issuer", e.target.value as HalalIssuer)}
          >
            <option value="BPJPH">{t("issuerBPJPH")}</option>
            <option value="MUI_legacy">{t("issuerMUI")}</option>
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-issued`} className="text-body font-semibold text-neutral-fg1">
            {t("issuedAt")}
          </label>
          <Input
            id={`${id}-issued`}
            type="date"
            value={cert.issuedAt ?? ""}
            onChange={(e) => set("issuedAt", e.target.value || null)}
            className="h-11"
          />
          {err("issuedAt") ? <ValidationMessage message={err("issuedAt")} /> : null}
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${id}-expires`} className="text-body font-semibold text-neutral-fg1">
            {t("expiresAt")}
          </label>
          <Input
            id={`${id}-expires`}
            type="date"
            min={tomorrow()}
            value={cert.expiresAt}
            aria-invalid={!!err("expiresAt")}
            aria-describedby={`${id}-expires-hint`}
            onChange={(e) => set("expiresAt", e.target.value)}
            className="h-11"
          />
          <p id={`${id}-expires-hint`} className="text-caption text-neutral-fg2">
            {t("expiresHint")}
          </p>
          {err("expiresAt") ? <ValidationMessage message={err("expiresAt")} /> : null}
        </div>
      </div>

      <fieldset>
        <legend className="text-body font-semibold text-neutral-fg1">{t("products")}</legend>
        {products.length === 0 ? (
          <p className="mt-1 text-body text-neutral-fg2">{t("noProducts")}</p>
        ) : (
          <div className="mt-2 grid gap-1 sm:grid-cols-2">
            {products.map((product) => (
              <div key={product.id} className="flex min-h-11 items-center">
                <Checkbox
                  label={product.name}
                  checked={cert.skuClusterIds.includes(product.id)}
                  onChange={(e) =>
                    set(
                      "skuClusterIds",
                      e.target.checked
                        ? [...cert.skuClusterIds, product.id]
                        : cert.skuClusterIds.filter((s) => s !== product.id),
                    )
                  }
                />
              </div>
            ))}
          </div>
        )}
        {err("skuClusterIds") ? <ValidationMessage message={err("skuClusterIds")} /> : null}
      </fieldset>

      <div className="flex flex-col gap-2">
        <span className="text-body font-semibold text-neutral-fg1">{t("photo")}</span>
        <div className="flex flex-wrap items-center gap-3">
          {photo ? (
            <div className="w-20 overflow-hidden rounded-sm border border-neutral-stroke2">
              <AssetThumb src={photo.thumb} alt={t("photoAlt")} hiddenLabel={t("photoAlt")} />
            </div>
          ) : null}
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            aria-expanded={pickPhoto}
            onClick={() => setPickPhoto((v) => !v)}
          >
            {t("photoPick")}
          </Button>
          {cert.photoAssetId ? (
            <Button
              type="button"
              variant="subtle"
              className="min-h-11"
              onClick={() => set("photoAssetId", null)}
            >
              {t("photoNone")}
            </Button>
          ) : null}
        </div>
        {pickPhoto ? (
          photos.length === 0 ? (
            <p className="text-body text-neutral-fg2">{t("photoEmpty")}</p>
          ) : (
            <ul className="grid grid-cols-4 gap-2 sm:grid-cols-6">
              {photos.map((option) => {
                const selected = option.id === cert.photoAssetId;
                return (
                  <li key={option.id}>
                    <button
                      type="button"
                      aria-pressed={selected}
                      aria-label={t("photoAlt")}
                      onClick={() => {
                        set("photoAssetId", option.id);
                        setPickPhoto(false);
                      }}
                      className={cn(
                        "block w-full overflow-hidden rounded-sm border outline-hidden focus-ring",
                        selected ? "border-2 border-primary" : "border-neutral-stroke2",
                      )}
                    >
                      <AssetThumb src={option.thumb} alt="" hiddenLabel={t("photoAlt")} />
                    </button>
                  </li>
                );
              })}
            </ul>
          )
        ) : null}
      </div>
    </Card>
  );
}

"use client";

import { useTranslations } from "next-intl";

import type { FontPairing } from "@/lib/actions/brand/brand.types";
import { brandFont } from "@/lib/brand/fonts";
import { cn } from "@/lib/utils";

/** One font pairing rendered with the business name as the headline (FR-017, FR-033). */
export function FontPairingPreview({
  pairing,
  businessName,
  className,
  size = "default",
}: {
  pairing: FontPairing;
  businessName: string;
  className?: string;
  /** `lg` is the brand board specimen: a larger headline and body. */
  size?: "default" | "lg";
}) {
  const lg = size === "lg";
  const t = useTranslations("brand.typography");
  const headline = brandFont(pairing.headline.family, pairing.headline.weight);
  const body = brandFont(pairing.body.family, pairing.body.weight);
  const legal = brandFont(pairing.legal.family, pairing.legal.weight);
  const label = (role: FontPairing["headline"]) =>
    t("font", { family: role.family, weight: role.weight });

  return (
    <span className={cn("flex flex-col text-left", lg ? "gap-3" : "gap-2", className)}>
      <span
        className={cn(
          "block break-words text-neutral-fg1",
          lg ? "text-title1" : "text-title3",
          headline.className,
        )}
        style={headline.style}
      >
        {businessName}
      </span>
      <span
        className={cn(
          "block text-neutral-fg1",
          lg ? "text-subtitle font-normal" : "text-body",
          body.className,
        )}
        style={body.style}
      >
        {t("bodySample")}
      </span>
      <span
        className={cn("block text-caption text-neutral-fg2", legal.className)}
        style={legal.style}
      >
        {t("legalSample")}
      </span>
      <span
        className={cn(
          "mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-caption text-neutral-fg2",
          lg && "border-t border-neutral-stroke2 pt-3",
        )}
      >
        <span>{t("headline")}</span>
        <span className="font-mono">{label(pairing.headline)}</span>
        <span>{t("body")}</span>
        <span className="font-mono">{label(pairing.body)}</span>
        <span>{t("legal")}</span>
        <span className="font-mono">{label(pairing.legal)}</span>
      </span>
    </span>
  );
}

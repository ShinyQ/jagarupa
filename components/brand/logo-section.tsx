"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Camera, Type } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import type { BrandProfile, KitLinks } from "@/lib/actions/brand/brand.types";
import { brandFont } from "@/lib/brand/fonts";
import { cn } from "@/lib/utils";

import { Checkerboard } from "@/components/library/asset-thumb";

import { paletteExtremes } from "./palette-utils";

const VARIANTS = [
  { key: "logo.primary", label: "primary", surface: "checker" },
  { key: "logo.onDark", label: "onDark", surface: "dark" },
  { key: "logo.monoWhite", label: "monoWhite", surface: "dark" },
  { key: "logo.monoBlack", label: "monoBlack", surface: "light" },
] as const;

/**
 * Logo and its four variants, or the text wordmark (FR-010 to FR-012). A logo
 * that failed the quality check shows catalogued retake tips and the
 * wordmark option (US1 scenario 5).
 */
export function LogoSection({
  profile,
  links,
  editable,
}: {
  profile: BrandProfile;
  links: KitLinks;
  editable: boolean;
}) {
  const t = useTranslations("brand.logo");
  const tRoot = useTranslations();
  const logo = profile.logo;
  const { dark, light } = paletteExtremes(profile.palette?.colors);
  const headline = profile.typography?.headline;

  if (logo?.source === "wordmark") {
    const font = brandFont(headline?.family ?? "", headline?.weight);
    return (
      <div className="flex flex-col gap-2">
        <div
          className="flex min-h-24 items-center justify-center rounded-md border border-neutral-stroke2 px-4 py-6"
          style={{ backgroundColor: light.hex }}
        >
          <p
            className={cn("text-center text-title2 break-words", font.className)}
            style={{ ...font.style, color: dark.hex }}
          >
            {profile.name}
          </p>
        </div>
        <p className="flex items-center gap-2 text-caption text-neutral-fg2">
          <Badge appearance="tint" color="neutral" size="sm">
            <Type aria-hidden strokeWidth={1.5} className="size-3" />
            {t("wordmark")}
          </Badge>
          {t("wordmarkHint")}
        </p>
      </div>
    );
  }

  const tips = (logo?.quality?.tipIds ?? []).filter((id) => tRoot.has(id));

  return (
    <div className="flex flex-col gap-3">
      <ul aria-label={t("variants")} className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {VARIANTS.map((variant) => {
          const link = links[variant.key];
          return (
            <li key={variant.key} className="flex flex-col gap-1">
              <div
                className={cn(
                  "relative flex aspect-square items-center justify-center overflow-hidden rounded-md border border-neutral-stroke2 p-3",
                  variant.surface === "checker" && "bg-neutral-bg3",
                )}
                style={
                  variant.surface === "dark"
                    ? { backgroundColor: dark.hex }
                    : variant.surface === "light"
                      ? { backgroundColor: light.hex }
                      : undefined
                }
              >
                {variant.surface === "checker" ? <Checkerboard /> : null}
                {link ? (
                  <img
                    src={link.url}
                    alt={t("alt", { name: profile.name })}
                    className="relative max-h-full max-w-full object-contain"
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                  />
                ) : null}
              </div>
              <span className="text-caption text-neutral-fg2">
                {t(`variant.${variant.label}`)}
              </span>
            </li>
          );
        })}
      </ul>
      {logo?.quality?.status === "needs_retake" ? (
        <div className="rounded-md border border-status-warning-border bg-status-warning-bg p-3">
          <p className="text-body font-semibold text-status-warning-fg">{t("needsRetake")}</p>
          {tips.length > 0 ? (
            <ul className="mt-1 list-disc pl-5 text-body text-neutral-fg1">
              {tips.map((id) => (
                <li key={id}>{tRoot(id)}</li>
              ))}
            </ul>
          ) : null}
          {editable ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {logo.assetId ? (
                <Link
                  href={`/app/library/upload?retakeOf=${logo.assetId}`}
                  className={cn(buttonVariants({ variant: "outline", size: "lg" }), "min-h-11")}
                >
                  <Camera aria-hidden />
                  {t("retake")}
                </Link>
              ) : null}
              <Link
                href="/app/brand/setup?noLogo=1"
                className={cn(buttonVariants({ variant: "subtle", size: "lg" }), "min-h-11")}
              >
                <Type aria-hidden />
                {t("useWordmark")}
              </Link>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

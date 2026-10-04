"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { BrandProfile, PaletteColor } from "@/lib/actions/brand/brand.types";
import { bestTextOn, formatRatio } from "@/lib/brand/contrast";

import { ContrastBadge } from "./contrast-badge";
import type { KitEditor } from "./kit-types";
import { paletteExtremes } from "./palette-utils";

const ColorSwapSheet = dynamic(() => import("./color-swap-sheet"), { ssr: false });

/**
 * Palette as big swatches by role with provenance and the best text contrast,
 * then the approved text pairs (FR-013, FR-014, FR-032).
 */
export function PaletteSection({
  profile,
  editor,
}: {
  profile: BrandProfile;
  editor?: KitEditor;
}) {
  const t = useTranslations("brand.palette");
  const locale = useLocale();
  const [editing, setEditing] = useState<PaletteColor | null>(null);
  const colors = profile.palette?.colors ?? [];
  const byKey = new Map(colors.map((c) => [c.key, c]));
  const colorName = (c: PaletteColor) => (locale === "en" ? c.nameEn : c.nameId);
  const { dark, light } = paletteExtremes(colors);

  return (
    <div className="flex flex-col gap-5">
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {colors.map((color) => {
          const text = bestTextOn(color.hex, [dark.hex, light.hex]);
          return (
            <li
              key={color.key}
              className="flex min-w-0 flex-col overflow-hidden rounded-lg border border-neutral-stroke2"
            >
              <span
                aria-hidden
                className="flex h-24 items-end p-3 md:h-28"
                style={{ backgroundColor: color.hex, color: text?.hex }}
              >
                <span className="font-display text-title2 leading-none">{t("pairSample")}</span>
              </span>
              <div className="flex min-w-0 flex-1 flex-col gap-1.5 p-3">
                <span className="truncate text-body font-semibold text-neutral-fg1">
                  {colorName(color)}
                </span>
                <span className="flex flex-wrap items-center gap-x-2 text-caption text-neutral-fg2">
                  <span>{t(`role.${color.role}`)}</span>
                  <span className="font-mono">{color.hex}</span>
                </span>
                <span className="flex flex-wrap items-center gap-1">
                  <ContrastBadge ratio={text?.ratio ?? null} compact />
                  <Badge appearance="tint" color="neutral" size="sm">
                    {t(`provenance.${color.provenance}`)}
                  </Badge>
                </span>
                {editor ? (
                  <Button
                    type="button"
                    variant="outline"
                    className="mt-auto w-full"
                    aria-label={t("swap", { name: colorName(color) })}
                    disabled={editor.pending}
                    onClick={() => setEditing(color)}
                  >
                    {t("change")}
                  </Button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>

      {(profile.palette?.approvedPairs ?? []).length > 0 ? (
        <div>
          <h3 className="text-subtitle text-neutral-fg1">{t("pairs")}</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {profile.palette.approvedPairs.slice(0, 12).map((pair) => {
              const text = byKey.get(pair.text);
              const background = byKey.get(pair.background);
              if (!text || !background) return null;
              return (
                <li
                  key={`${pair.text}-${pair.background}`}
                  aria-label={t("pairLabel", {
                    text: colorName(text),
                    background: colorName(background),
                  })}
                  className="flex items-center gap-2 rounded-full bg-neutral-bg3 py-1 pr-3 pl-1"
                >
                  <span
                    aria-hidden
                    className="inline-flex size-9 items-center justify-center rounded-full font-display text-body font-bold"
                    style={{ backgroundColor: background.hex, color: text.hex }}
                  >
                    {t("pairSample")}
                  </span>
                  <span className="font-mono text-caption text-neutral-fg2 tabular-nums">
                    {`${formatRatio(pair.ratio)}:1`}
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {editing && editor ? (
        <ColorSwapSheet
          color={editing}
          profile={profile}
          editor={editor}
          onClose={() => setEditing(null)}
        />
      ) : null}
    </div>
  );
}

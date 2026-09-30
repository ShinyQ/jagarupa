"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { BrandProfile, PaletteColor } from "@/lib/actions/brand/brand.types";
import { formatRatio } from "@/lib/brand/contrast";

import type { KitEditor } from "./kit-types";

const ColorSwapSheet = dynamic(() => import("./color-swap-sheet"), { ssr: false });

/** Palette by role with provenance, and the approved text pairs (FR-013, FR-014, FR-032). */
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

  return (
    <div className="flex flex-col gap-4">
      <ul className="flex flex-col divide-y divide-neutral-stroke2 rounded-md border border-neutral-stroke2">
        {colors.map((color) => (
          <li key={color.key} className="flex min-h-14 items-center gap-3 px-3 py-2">
            <span
              aria-hidden
              className="size-10 shrink-0 rounded-sm border border-neutral-stroke1"
              style={{ backgroundColor: color.hex }}
            />
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-body font-semibold text-neutral-fg1">
                {colorName(color)}
              </span>
              <span className="flex flex-wrap items-center gap-2 text-caption text-neutral-fg2">
                <span>{t(`role.${color.role}`)}</span>
                <span className="font-mono">{color.hex}</span>
                <Badge appearance="outline" color="neutral" size="sm">
                  {t(`provenance.${color.provenance}`)}
                </Badge>
              </span>
            </div>
            {editor ? (
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                aria-label={t("swap", { name: colorName(color) })}
                disabled={editor.pending}
                onClick={() => setEditing(color)}
              >
                {t("change")}
              </Button>
            ) : null}
          </li>
        ))}
      </ul>

      {(profile.palette?.approvedPairs ?? []).length > 0 ? (
        <div>
          <h3 className="text-body font-semibold text-neutral-fg1">{t("pairs")}</h3>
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
                  className="flex items-center gap-2 rounded-sm border border-neutral-stroke2 py-1 pr-2 pl-1"
                >
                  <span
                    aria-hidden
                    className="inline-flex size-8 items-center justify-center rounded-sm text-body font-semibold"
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

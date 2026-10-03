"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import type { BrandProfile, FontPairing } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

import { FontPairingPreview } from "./font-pairing-preview";
import type { KitEditor } from "./kit-types";

/** Headline, body and legal fonts; in edit mode the 3 pairings to choose from (FR-033). */
export function TypographySection({
  profile,
  fontPairings,
  selectedPairing,
  editor,
}: {
  profile: BrandProfile;
  fontPairings?: FontPairing[];
  selectedPairing?: number;
  editor?: KitEditor;
}) {
  const t = useTranslations("brand.typography");
  const current: FontPairing | null = profile.typography?.headline
    ? {
        headline: profile.typography.headline,
        body: profile.typography.body,
        legal: profile.typography.legal,
      }
    : null;

  if (!editor || !fontPairings || fontPairings.length === 0) {
    return current ? (
      <FontPairingPreview
        pairing={current}
        businessName={profile.name}
        size="lg"
        className="rounded-lg bg-neutral-bg3 p-4 md:p-5"
      />
    ) : null;
  }

  return (
    <fieldset>
      <legend className="text-body text-neutral-fg2">{t("choose")}</legend>
      <div className="mt-3 grid gap-3 md:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
        {fontPairings.map((pairing, index) => {
          const selected = index === (selectedPairing ?? 0);
          return (
            <button
              key={index}
              type="button"
              aria-pressed={selected}
              aria-label={t("use", { n: index + 1 })}
              disabled={editor.pending}
              onClick={() => {
                if (!selected) void editor.patch({ fontPairingIndex: index });
              }}
              className={cn(
                "flex flex-col gap-2 rounded-lg border bg-card p-3 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr disabled:opacity-60 motion-reduce:transition-none",
                selected
                  ? "border-primary bg-brand-subtle"
                  : "border-neutral-stroke2 hover:border-border-strong active:bg-neutral-bg2",
              )}
            >
              <span className="flex items-center gap-2 text-caption font-semibold text-neutral-fg2">
                {t("option", { n: index + 1 })}
                {selected ? (
                  <Badge appearance="filled" color="brand" size="sm">
                    {t("current")}
                  </Badge>
                ) : null}
              </span>
              <FontPairingPreview pairing={pairing} businessName={profile.name} />
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

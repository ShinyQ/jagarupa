import type { ReactNode } from "react";

import { getLocale, getTranslations } from "next-intl/server";

import type { BrandProfile, KitLinks, KitVersionView } from "@/lib/actions/brand/brand.types";
import { brandFont } from "@/lib/brand/fonts";
import { cn } from "@/lib/utils";

import { paletteExtremes } from "./palette-utils";

type ChangeKey = "logo" | "palette" | "typography" | "tone" | "photography" | "presets" | "do_dont";

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** Kit sections that differ between a version and the one before it. */
export function changedSections(current: BrandProfile, previous: BrandProfile): ChangeKey[] {
  const out: ChangeKey[] = [];
  if (!same(current.logo, previous.logo) || current.name !== previous.name) out.push("logo");
  const hexes = (p: BrandProfile) => (p.palette?.colors ?? []).map((c) => c.hex.toLowerCase());
  if (!same(hexes(current), hexes(previous))) out.push("palette");
  const fonts = (p: BrandProfile) => [p.typography?.headline, p.typography?.body, p.typography?.legal];
  if (!same(fonts(current), fonts(previous))) out.push("typography");
  const voice = (p: BrandProfile) => [p.tagline, p.tone?.register, p.tone?.sapaan, p.tone?.emojiMax, p.tone?.principles];
  if (!same(voice(current), voice(previous))) out.push("tone");
  if (!same(current.photography, previous.photography)) out.push("photography");
  if (!same(current.stylePresets, previous.stylePresets)) out.push("presets");
  if (!same([current.do, current.dont], [previous.do, previous.dont])) out.push("do_dont");
  return out;
}

export type VersionDetailSlots = { logo: ReactNode; body: ReactNode };

/** Small logo tile: the primary logo image, or the wordmark in the headline font. */
async function LogoPreview({ profile, links }: { profile: BrandProfile; links: KitLinks }) {
  const t = await getTranslations("brand.logo");
  const link = links["logo.primary"];
  const tile =
    "flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-neutral-stroke2 bg-white p-2 md:size-24";
  if (profile.logo?.source !== "wordmark" && link) {
    return (
      <div className={tile}>
        <img
          src={link.url}
          alt={t("alt", { name: profile.name })}
          className="max-h-full max-w-full object-contain"
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
        />
      </div>
    );
  }
  const headline = profile.typography?.headline;
  const font = brandFont(headline?.family ?? "", headline?.weight);
  const { dark } = paletteExtremes(profile.palette?.colors);
  return (
    <div className={tile} role="img" aria-label={t("alt", { name: profile.name })}>
      <span
        aria-hidden
        className={cn("line-clamp-2 text-center text-body leading-tight break-words", font.className)}
        style={{ ...font.style, color: dark.hex }}
      >
        {profile.name}
      </span>
    </div>
  );
}

/**
 * One version's visual summary for the history list (spec 017 B8): logo
 * preview, the palette as named swatches and what changed against the
 * version before it.
 */
export async function buildVersionDetail(
  view: KitVersionView,
  previous: KitVersionView | null,
): Promise<VersionDetailSlots> {
  const [t, tb, locale] = await Promise.all([
    getTranslations("brand.history"),
    getTranslations("brand.section"),
    getLocale(),
  ]);
  const profile = view.kit.profile;
  const colors = (profile.palette?.colors ?? []).slice(0, 8);
  const origin = view.kit.origin;
  const changes = previous ? changedSections(profile, previous.kit.profile) : [];

  let summary: string;
  if (origin?.kind === "rollback" && origin.rollbackOf) {
    summary = t("changes.restored", { version: origin.rollbackOf });
  } else if (!previous) {
    summary = t("changes.first");
  } else if (changes.length === 0) {
    summary = t("changes.none");
  } else {
    summary = t("changes.label");
  }

  return {
    logo: <LogoPreview profile={profile} links={view.links ?? {}} />,
    body: (
      <div className="flex min-w-0 flex-col gap-3">
        <ul aria-label={t("paletteLabel", { version: view.version })} className="flex flex-wrap gap-2">
          {colors.map((color) => {
            const name = locale === "en" ? color.nameEn : color.nameId;
            return (
              <li key={color.key} className="flex min-h-9 items-center gap-2 rounded-full bg-neutral-bg3 py-1 pr-3 pl-1">
                <span
                  aria-hidden
                  className="size-7 shrink-0 rounded-full border border-neutral-stroke2"
                  style={{ backgroundColor: color.hex }}
                />
                <span className="max-w-40 truncate text-caption text-neutral-fg1">{name}</span>
              </li>
            );
          })}
        </ul>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-caption font-semibold text-neutral-fg2">{summary}</span>
          {origin?.kind !== "rollback"
            ? changes.map((key) => (
                <span
                  key={key}
                  className="inline-flex min-h-8 items-center rounded-full bg-brand-subtle px-3 text-caption font-semibold text-brand-subtle-foreground"
                >
                  {tb(key)}
                </span>
              ))
            : null}
        </div>
      </div>
    ),
  };
}

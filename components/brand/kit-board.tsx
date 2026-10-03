import type { ReactNode } from "react";

import { getLocale, getTranslations } from "next-intl/server";

import { Quote } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { Bilingual, KitSection } from "@/lib/actions/brand/brand.types";

import { DoDontSection } from "./do-dont-section";
import { FontPairingPreview } from "./font-pairing-preview";
import { sectionReady } from "./kit-sections";
import type { KitCardData } from "./kit-types";
import { LogoSection } from "./logo-section";
import { PaletteSection } from "./palette-section";
import { PhotoStyleSection } from "./photo-style-section";
import { PresetsSection } from "./presets-section";
import { RulesSummary } from "./rules-summary";
import { SectionShell } from "./section-shell";

/** Phones read logo, colors, then the rest; the desktop board keeps its columns. */
const LATER = "max-lg:order-1";

const CHIP =
  "inline-flex min-h-9 items-center rounded-full px-3.5 py-1.5 text-body font-semibold";

/**
 * Read-only brand board for a confirmed kit version (spec 017 B8). Server
 * rendered: the left column holds the logo at its own height and a "Fonts
 * and voice" card that fills the rest next to the colors, so the board has
 * no empty hole; principles and sample captions follow at full width. The
 * draft editor keeps using `KitCard`.
 */
export async function KitBoard({ data }: { data: KitCardData }) {
  const [t, locale] = await Promise.all([getTranslations("brand"), getLocale()]);
  const profile = { ...data.profile, name: data.profile?.name ?? "" };
  const links = data.links ?? {};
  const ready = (section: KitSection) => sectionReady(data, section);
  const pick = (value: Bilingual | null | undefined): string => {
    if (!value) return "";
    return locale === "en" ? value.en || value.id : value.id || value.en;
  };
  const tone = ready("tone") ? profile.tone : null;
  const typography = ready("typography") ? profile.typography : null;

  const shell = (section: KitSection, className: string, body: ReactNode) =>
    ready(section) ? (
      <SectionShell id={section} title={t(`section.${section}`)} className={className}>
        {body}
      </SectionShell>
    ) : null;

  return (
    <div className="grid grid-cols-1 gap-3 md:gap-4 lg:grid-cols-12">
      <div className="contents lg:col-span-5 lg:flex lg:min-w-0 lg:flex-col lg:gap-4">
        {shell("logo", "", <LogoSection profile={profile} links={links} editable={false} />)}
        {typography || tone ? (
          <SectionShell id="fonts-voice" title={t("board.fontsVoice")} className={`flex-1 ${LATER}`}>
            <div className="flex flex-col gap-5">
              {typography ? (
                <FontPairingPreview
                  pairing={{
                    headline: typography.headline,
                    body: typography.body,
                    legal: typography.legal,
                  }}
                  businessName={profile.name}
                  size="lg"
                  className="rounded-lg bg-neutral-bg3 p-4 md:p-5"
                />
              ) : null}
              {tone ? (
                <div className="flex flex-col gap-3">
                  {profile.tagline ? (
                    <figure>
                      <figcaption className="text-caption text-neutral-fg2">
                        {t("tone.tagline")}
                      </figcaption>
                      <blockquote className="mt-0.5 font-display text-title3 text-neutral-fg1">
                        {pick(profile.tagline)}
                      </blockquote>
                    </figure>
                  ) : null}
                  <ul aria-label={t("board.voiceTraits")} className="flex flex-wrap gap-2">
                    <li className={`${CHIP} bg-brand-subtle text-brand-subtle-foreground`}>
                      {t(`register.${tone.register}.label`)}
                    </li>
                    <li className={`${CHIP} bg-neutral-bg3 text-neutral-fg1`}>
                      {`${t("sapaan.label")}: ${tone.sapaan}`}
                    </li>
                    <li className={`${CHIP} bg-neutral-bg3 text-neutral-fg1`}>
                      {t("tone.emoji", { count: tone.emojiMax })}
                    </li>
                  </ul>
                  <p className="max-w-[60ch] text-body text-neutral-fg2">
                    {t(`register.${tone.register}.description`)}
                  </p>
                </div>
              ) : null}
            </div>
          </SectionShell>
        ) : null}
      </div>
      {shell("palette", "lg:col-span-7", <PaletteSection profile={profile} />)}
      {tone ? (
        <SectionShell id="tone" title={t("section.tone")} className={`lg:col-span-12 ${LATER}`}>
          <div className="flex flex-col gap-4">
            {tone.reviewFlag ? (
              <MessageBar intent="warning">{t("tone.reviewFlag")}</MessageBar>
            ) : null}
            <div className="grid gap-5 lg:grid-cols-2 lg:gap-8">
              <div>
                <h3 className="text-subtitle text-neutral-fg1">{t("tone.principles")}</h3>
                <ol className="mt-2 flex flex-col gap-2">
                  {(tone.principles ?? []).map((p, i) => (
                    <li key={i} className="flex gap-3 text-body text-neutral-fg1">
                      <span
                        aria-hidden
                        className="inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-brand-subtle text-caption font-semibold text-brand-subtle-foreground tabular-nums"
                      >
                        {i + 1}
                      </span>
                      <span className="min-w-0">{pick(p)}</span>
                    </li>
                  ))}
                </ol>
              </div>
              <div>
                <h3 className="text-subtitle text-neutral-fg1">{t("tone.samples")}</h3>
                <ul className="mt-2 flex flex-col items-start gap-2">
                  {(tone.samples ?? []).map((s, i) => (
                    <li
                      key={i}
                      className="flex max-w-full gap-2 rounded-2xl rounded-bl-sm bg-neutral-bg3 px-4 py-3 text-body text-neutral-fg1"
                    >
                      <Quote
                        aria-hidden
                        strokeWidth={ICON_STROKE}
                        className="mt-0.5 size-4 shrink-0 text-brand-foreground"
                      />
                      <span className="min-w-0">{pick(s)}</span>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-caption text-neutral-fg2">
                  {t("tone.rules", {
                    exclamation: tone.exclamationMax ?? 1,
                    words: tone.captionMaxWords ?? 60,
                  })}
                </p>
              </div>
            </div>
          </div>
        </SectionShell>
      ) : null}
      {shell("photography", `lg:col-span-12 ${LATER}`, <PhotoStyleSection profile={profile} />)}
      {shell(
        "presets",
        `lg:col-span-12 ${LATER}`,
        <PresetsSection profile={profile} links={links} />,
      )}
      {shell("do_dont", `lg:col-span-12 ${LATER}`, <DoDontSection profile={profile} />)}
      {shell(
        "rubric",
        `lg:col-span-12 ${LATER}`,
        <RulesSummary rubric={data.rubric} rulesPacks={data.rulesPacks} />,
      )}
    </div>
  );
}

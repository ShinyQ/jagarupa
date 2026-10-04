"use client";

import type { ReactNode } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  KEEPABLE_SECTIONS,
  KIT_SECTIONS,
  type KeepableSection,
  type KitSection,
} from "@/lib/actions/brand/brand.types";

import { DiffMarker } from "./diff-marker";
import { sectionReady } from "./kit-sections";
import type { KitCardData, KitEditor } from "./kit-types";
import { LogoSection } from "./logo-section";
import { PaletteSection } from "./palette-section";
import { SectionShell } from "./section-shell";
import { SectionSkeleton } from "./section-skeleton";
import { ToneSection } from "./tone-section";
import { TypographySection } from "./typography-section";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// Lower board sections load as their own chunks (server rendered) to keep the
// draft screen inside the seller first-load budget (FR-032).
const PhotoStyleSection = dynamic(() =>
  import("./photo-style-section").then((m) => m.PhotoStyleSection),
);
const PresetsSection = dynamic(() => import("./presets-section").then((m) => m.PresetsSection));
const DoDontSection = dynamic(() => import("./do-dont-section").then((m) => m.DoDontSection));
const RulesSummary = dynamic(() => import("./rules-summary").then((m) => m.RulesSummary));

/** Brand board layout: tiles pair up on wide screens, lists run full width. */
export const KIT_BOARD_SPAN: Record<KitSection, string> = {
  logo: "lg:col-span-5",
  palette: "lg:col-span-7",
  typography: "lg:col-span-7",
  tone: "lg:col-span-5",
  photography: "lg:col-span-12",
  presets: "lg:col-span-12",
  do_dont: "lg:col-span-12",
  rubric: "lg:col-span-12",
};

function isKeepable(section: KitSection): section is KeepableSection {
  return (KEEPABLE_SECTIONS as readonly string[]).includes(section);
}

/**
 * Mobile-first kit card as a brand board (FR-031, spec 017): Logo, Warna,
 * Huruf, Gaya bicara, Gaya foto, Preset, Boleh dan jangan and Aturan. Read mode without `editor`; draft edit
 * mode with it. Pending sections render a skeleton while the run fills them.
 */
export function KitCard({ data, editor }: { data: KitCardData; editor?: KitEditor }) {
  const t = useTranslations("brand");
  const profile = { ...data.profile, name: data.profile?.name ?? "" };
  const links = data.links ?? {};
  const regeneration = typeof data.basedOnVersion === "number";

  const body: Record<KitSection, () => ReactNode> = {
    logo: () => <LogoSection profile={profile} links={links} editable={!!editor} />,
    palette: () => <PaletteSection profile={profile} editor={editor} />,
    typography: () => (
      <TypographySection
        profile={profile}
        fontPairings={data.fontPairings}
        selectedPairing={data.selectedPairing}
        editor={editor}
      />
    ),
    tone: () => <ToneSection profile={profile} editor={editor} />,
    photography: () => <PhotoStyleSection profile={profile} />,
    presets: () => <PresetsSection profile={profile} links={links} editor={editor} />,
    do_dont: () => <DoDontSection profile={profile} editor={editor} />,
    rubric: () => <RulesSummary rubric={data.rubric} rulesPacks={data.rulesPacks} />,
  };

  return (
    <div className="grid grid-cols-1 gap-3 md:gap-4 lg:grid-cols-12">
      {KIT_SECTIONS.map((section) => {
        const state = data.sections?.[section];
        const title = t(`section.${section}`);
        const pending = !sectionReady(data, section);
        const blockers = (data.blockers ?? []).filter((b) => b.section === section);
        return (
          <SectionShell
            key={section}
            id={section}
            title={title}
            className={KIT_BOARD_SPAN[section]}
            markers={
              <>
                {state?.status === "warning" ? (
                  <Badge appearance="tint" color="warning" size="default">
                    <TriangleAlert aria-hidden strokeWidth={ICON_STROKE} className="size-3" />
                    {t("review.warningsTitle")}
                  </Badge>
                ) : null}
                <DiffMarker
                  state={state}
                  regeneration={regeneration}
                  pending={editor?.pending}
                  onKeepOld={
                    editor && isKeepable(section)
                      ? () => editor.keepFromActive(section)
                      : undefined
                  }
                />
              </>
            }
          >
            {pending ? (
              <SectionSkeleton label={t("review.pending")} />
            ) : (
              <>
                {blockers.length > 0 ? (
                  <ul className="mb-3 flex flex-col gap-1" role="alert">
                    {blockers.map((blocker) => (
                      <li
                        key={`${blocker.code}-${blocker.term}`}
                        className="rounded-md bg-status-danger-bg px-3 py-2 text-body text-status-danger-fg"
                      >
                        {t("blocker.term", { term: blocker.term })}
                      </li>
                    ))}
                  </ul>
                ) : null}
                {body[section]()}
              </>
            )}
          </SectionShell>
        );
      })}
    </div>
  );
}

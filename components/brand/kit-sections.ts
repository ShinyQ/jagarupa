import type { KitSection } from "@/lib/actions/brand/brand.types";

import type { KitCardData } from "./kit-types";

function present(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === "object") return Object.keys(value as object).length > 0;
  return true;
}

/**
 * True when the kit data needed to render a section exists. While a kit run
 * is in progress the draft profile is partial (only finished sections have
 * keys), so a section renders only when its status is not pending AND its
 * data is present.
 */
export function sectionHasData(data: KitCardData, section: KitSection): boolean {
  const profile = (data.profile ?? {}) as Partial<KitCardData["profile"]>;
  switch (section) {
    case "logo":
      return present(profile.logo);
    case "palette":
      return present(profile.palette?.colors);
    case "typography":
      return present(profile.typography?.headline);
    case "tone":
      return present(profile.tone);
    case "photography":
      return present(profile.photography);
    case "presets":
      return present(profile.stylePresets);
    case "do_dont":
      return present(profile.do) || present(profile.dont);
    case "rubric":
      return present(data.rubric) || present(data.rulesPacks);
  }
}

export function sectionReady(data: KitCardData, section: KitSection): boolean {
  return data.sections?.[section]?.status !== "pending" && sectionHasData(data, section);
}

"use client";

import { useTranslations } from "next-intl";

import type { BrandProfile } from "@/lib/actions/brand/brand.types";

import { useBilingual } from "./use-bilingual";

/** Lighting, backgrounds, props, angle, grade and scene ideas from the seller's photos (FR-019). */
export function PhotoStyleSection({ profile }: { profile: BrandProfile }) {
  const t = useTranslations("brand.photo");
  const pick = useBilingual();
  const photo = profile.photography;
  if (!photo) return null;
  const rows: Array<{ label: string; value: string }> = [
    { label: t("lighting"), value: pick(photo.lighting) },
    { label: t("backgrounds"), value: (photo.backgrounds ?? []).map(pick).join(", ") },
    { label: t("props"), value: (photo.props ?? []).map(pick).join(", ") },
    { label: t("angle"), value: pick(photo.angle) },
    { label: t("grade"), value: pick(photo.grade) },
  ].filter((row) => row.value);

  return (
    <div className="flex flex-col gap-3">
      <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-[8rem_1fr]">
        {rows.map((row) => (
          <div key={row.label} className="contents">
            <dt className="text-caption text-neutral-fg2 sm:text-body">{row.label}</dt>
            <dd className="text-body text-neutral-fg1">{row.value}</dd>
          </div>
        ))}
      </dl>
      {(photo.sceneLibrary ?? []).length > 0 ? (
        <div>
          <h3 className="text-body font-semibold text-neutral-fg1">{t("scenes")}</h3>
          <ul className="mt-1 list-disc pl-5 text-body text-neutral-fg1">
            {photo.sceneLibrary.map((scene, i) => (
              <li key={i}>{pick(scene)}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

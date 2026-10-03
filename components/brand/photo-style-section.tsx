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
  const rows: Array<{ label: string; values: string[] }> = [
    { label: t("lighting"), values: [pick(photo.lighting)] },
    { label: t("backgrounds"), values: (photo.backgrounds ?? []).map(pick) },
    { label: t("props"), values: (photo.props ?? []).map(pick) },
    { label: t("angle"), values: [pick(photo.angle)] },
    { label: t("grade"), values: [pick(photo.grade)] },
  ]
    .map((row) => ({ ...row, values: row.values.filter(Boolean) }))
    .filter((row) => row.values.length > 0);
  const scenes = (photo.sceneLibrary ?? []).map(pick).filter(Boolean);

  return (
    <div className="flex flex-col gap-4">
      <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        {rows.map((row) => (
          <div key={row.label} className="flex min-w-0 flex-col gap-2 rounded-lg bg-neutral-bg3 p-3">
            <dt className="text-caption text-neutral-fg2">{row.label}</dt>
            <dd className="flex flex-wrap gap-1.5">
              {row.values.length === 1 ? (
                <span className="text-body font-semibold text-neutral-fg1">{row.values[0]}</span>
              ) : (
                row.values.map((value, i) => (
                  <span
                    key={i}
                    className="inline-flex min-h-7 items-center rounded-full bg-card px-3 text-caption font-semibold text-neutral-fg1"
                  >
                    {value}
                  </span>
                ))
              )}
            </dd>
          </div>
        ))}
      </dl>
      {scenes.length > 0 ? (
        <div>
          <h3 className="text-subtitle text-neutral-fg1">{t("scenes")}</h3>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {scenes.map((scene, i) => (
              <li
                key={i}
                className="flex gap-3 rounded-lg border border-neutral-stroke2 p-3 text-body text-neutral-fg1"
              >
                <span
                  aria-hidden
                  className="inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-neutral-bg3 text-caption font-semibold text-neutral-fg2 tabular-nums"
                >
                  {i + 1}
                </span>
                <span className="min-w-0">{scene}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

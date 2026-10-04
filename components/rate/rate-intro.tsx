"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import { ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { RaterSegment } from "@/lib/types/eval";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const SEGMENTS: ReadonlyArray<{ value: RaterSegment; key: "segmentUmkmSeller" | "segmentInstagramUser" | "segmentOther" }> = [
  { value: "umkm_seller", key: "segmentUmkmSeller" },
  { value: "instagram_user", key: "segmentInstagramUser" },
  { value: "other", key: "segmentOther" },
];

/** Bahasa intro, consent note and optional self-declared segment (FR-053, FR-054). */
export function RateIntro({
  total,
  resuming,
  segment,
  onSegmentChange,
  onStart,
}: {
  total: number;
  resuming: boolean;
  segment: RaterSegment | null;
  onSegmentChange: (segment: RaterSegment | null) => void;
  onStart: () => void;
}) {
  const t = useTranslations("rate.intro");
  const groupId = useId();
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-title2 text-neutral-fg1">{t("title")}</h1>
      <p className="text-body text-neutral-fg1">{t("body", { total })}</p>
      <p className="text-body text-neutral-fg2">{t("time")}</p>
      <section className="rounded-lg bg-neutral-bg3 p-4">
        <h2 className="flex items-center gap-2 text-body font-semibold text-neutral-fg1">
          <ShieldCheck aria-hidden className="size-5 text-tone-teal-fg" strokeWidth={ICON_STROKE} />
          {t("consentTitle")}
        </h2>
        <p className="mt-1 text-body text-neutral-fg2">{t("consent")}</p>
      </section>
      {!resuming ? (
        <fieldset className="flex flex-col gap-2">
          <legend id={groupId} className="mb-1 text-body font-semibold text-neutral-fg1">
            {t("segment")}
          </legend>
          {SEGMENTS.map((s) => (
            <label
              key={s.value}
              className="flex min-h-11 cursor-pointer items-center gap-3 rounded-md border border-input bg-card px-3 text-body text-neutral-fg1 transition-colors duration-150 ease-jr hover:bg-subtle-hover has-[:checked]:border-primary has-[:checked]:bg-tone-brand-bg has-[:checked]:font-semibold has-[:checked]:text-tone-brand-fg has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]"
            >
              <input
                type="radio"
                name="segment"
                value={s.value}
                checked={segment === s.value}
                onChange={() => onSegmentChange(s.value)}
                className="size-4 accent-[hsl(var(--primary))]"
              />
              {t(s.key)}
            </label>
          ))}
          <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-md border border-input bg-card px-3 text-body text-neutral-fg2 transition-colors duration-150 ease-jr hover:bg-subtle-hover has-[:checked]:border-primary has-[:checked]:bg-tone-brand-bg has-[:checked]:font-semibold has-[:checked]:text-tone-brand-fg has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]">
            <input
              type="radio"
              name="segment"
              value=""
              checked={segment === null}
              onChange={() => onSegmentChange(null)}
              className="size-4 accent-[hsl(var(--primary))]"
            />
            {t("segmentSkip")}
          </label>
        </fieldset>
      ) : null}
      <Button type="button" variant="primary" size="lg" className="w-full" onClick={onStart}>
        {resuming ? t("resume") : t("start")}
      </Button>
    </div>
  );
}

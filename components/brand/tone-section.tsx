"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Pencil, Quote } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { BrandProfile } from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";
import { useBilingual } from "./use-bilingual";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const ToneEditSheet = dynamic(() => import("./tone-edit-sheet"), { ssr: false });

/** Voice: tagline, register, sapaan, emoji budget, principles and samples (FR-018). */
export function ToneSection({
  profile,
  editor,
}: {
  profile: BrandProfile;
  editor?: KitEditor;
}) {
  const t = useTranslations("brand.tone");
  const tb = useTranslations("brand");
  const pick = useBilingual();
  const [open, setOpen] = useState(false);
  const tone = profile.tone;
  if (!tone) return null;

  return (
    <div className="flex flex-col gap-4">
      {profile.tagline ? (
        <div className="rounded-lg bg-neutral-bg3 p-4">
          <p className="text-caption text-neutral-fg2">{t("tagline")}</p>
          <p className="mt-1 font-display text-title3 text-neutral-fg1">{pick(profile.tagline)}</p>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Badge appearance="tint" color="brand" size="lg">
          {tb(`register.${tone.register}.label`)}
        </Badge>
        <Badge appearance="tint" color="neutral" size="lg">
          {`${tb("sapaan.label")}: ${tone.sapaan}`}
        </Badge>
        <Badge appearance="tint" color="neutral" size="lg">
          {t("emoji", { count: tone.emojiMax })}
        </Badge>
      </div>
      <p className="text-body text-neutral-fg2">
        {tb(`register.${tone.register}.description`)}
      </p>
      {tone.reviewFlag ? <MessageBar intent="warning">{t("reviewFlag")}</MessageBar> : null}
      <div>
        <h3 className="text-subtitle text-neutral-fg1">{t("principles")}</h3>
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
        <h3 className="text-subtitle text-neutral-fg1">{t("samples")}</h3>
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
          {t("rules", {
            exclamation: tone.exclamationMax ?? 1,
            words: tone.captionMaxWords ?? 60,
          })}
        </p>
      </div>
      {editor ? (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          disabled={editor.pending}
          onClick={() => setOpen(true)}
        >
          <Pencil aria-hidden />
          {t("editTitle")}
        </Button>
      ) : null}
      {open && editor ? (
        <ToneEditSheet profile={profile} editor={editor} onClose={() => setOpen(false)} />
      ) : null}
    </div>
  );
}

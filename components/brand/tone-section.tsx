"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Pencil } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { BrandProfile } from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";
import { useBilingual } from "./use-bilingual";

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
    <div className="flex flex-col gap-3">
      {profile.tagline ? (
        <div>
          <p className="text-caption text-neutral-fg2">{t("tagline")}</p>
          <p className="text-subtitle text-neutral-fg1">{pick(profile.tagline)}</p>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Badge appearance="tint" color="brand" size="default">
          {tb(`register.${tone.register}.label`)}
        </Badge>
        <Badge appearance="outline" color="neutral" size="default">
          {`${tb("sapaan.label")}: ${tone.sapaan}`}
        </Badge>
        <Badge appearance="outline" color="neutral" size="default">
          {t("emoji", { count: tone.emojiMax })}
        </Badge>
      </div>
      <p className="text-body text-neutral-fg2">
        {tb(`register.${tone.register}.description`)}
      </p>
      {tone.reviewFlag ? <MessageBar intent="warning">{t("reviewFlag")}</MessageBar> : null}
      <div>
        <h3 className="text-body font-semibold text-neutral-fg1">{t("principles")}</h3>
        <ol className="mt-1 list-decimal pl-5 text-body text-neutral-fg1">
          {(tone.principles ?? []).map((p, i) => (
            <li key={i}>{pick(p)}</li>
          ))}
        </ol>
      </div>
      <div>
        <h3 className="text-body font-semibold text-neutral-fg1">{t("samples")}</h3>
        <ul className="mt-1 flex flex-col gap-2">
          {(tone.samples ?? []).map((s, i) => (
            <li
              key={i}
              className="rounded-md border border-neutral-stroke2 bg-neutral-bg2 p-3 text-body text-neutral-fg1"
            >
              {pick(s)}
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
          size="lg"
          className="min-h-11 self-start"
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

"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Check, Copy } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PackCaption } from "@/lib/types/listing-pack";

/** Caption text with its hashtags, as shared and copied. */
export function captionText(caption: PackCaption): string {
  const tags = (caption.hashtags ?? []).map((tag) => (tag.startsWith("#") ? tag : `#${tag}`));
  return tags.length > 0 ? `${caption.text}\n\n${tags.join(" ")}` : caption.text;
}

function CaptionBlock({ caption }: { caption: PackCaption }) {
  const t = useTranslations("listingPack.captions");
  const [copied, setCopied] = useState(false);
  const text = captionText(caption);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex flex-col gap-2 rounded-md border border-neutral-stroke2 p-3" lang={caption.lang}>
      <div className="flex items-center gap-2">
        <h3 className="min-w-0 flex-1 text-caption font-semibold text-neutral-fg2">{t(`lang.${caption.lang}`)}</h3>
        <Button type="button" variant="outline" className="min-h-11 md:min-h-8" onClick={copy}>
          {copied ? <Check aria-hidden className="text-status-success-fg" /> : <Copy aria-hidden />}
          {t("copy")}
        </Button>
      </div>
      <p className="whitespace-pre-line text-body text-neutral-fg1">{text}</p>
      <span className="sr-only" role="status">
        {copied ? t("copied") : ""}
      </span>
    </div>
  );
}

/** Captions per language with a copy button each (FR-047). */
export function CaptionPanel({ captions }: { captions: PackCaption[] }) {
  const t = useTranslations("listingPack.captions");
  return (
    <section aria-labelledby="pack-captions" className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4">
      <h2 id="pack-captions" className="text-subtitle font-semibold text-neutral-fg1">
        {t("title")}
      </h2>
      {captions.length === 0 ? (
        <p className="text-body text-neutral-fg3">{t("empty")}</p>
      ) : (
        captions.map((caption) => <CaptionBlock key={caption.lang} caption={caption} />)
      )}
    </section>
  );
}

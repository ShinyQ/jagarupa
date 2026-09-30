"use client";

import { useLocale, useTranslations } from "next-intl";

import type { PackCard } from "@/lib/types/listing-pack";

/** Pixels, KB and format of a composed file (FR-047). */
export function FileFacts({ card }: { card: PackCard }) {
  const t = useTranslations("listingPack.facts");
  const locale = useLocale();
  const facts: string[] = [];
  if (card.width && card.height) facts.push(t("pixels", { width: card.width, height: card.height }));
  if (typeof card.bytes === "number") {
    const kb = new Intl.NumberFormat(locale === "en" ? "en-US" : "id-ID").format(Math.max(1, Math.round(card.bytes / 1024)));
    facts.push(t("size", { kb }));
  }
  if (card.format) facts.push(card.format.toUpperCase());
  if (facts.length === 0 && !card.maxCount) return null;
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1 text-caption text-neutral-fg2" aria-label={t("label")}>
      {facts.map((fact) => (
        <li key={fact} className="font-mono tabular-nums">
          {fact}
        </li>
      ))}
      {card.fileName ? <li className="min-w-0 truncate font-mono">{card.fileName}</li> : null}
      {card.maxCount ? <li>{t("maxCount", { count: card.maxCount })}</li> : null}
    </ul>
  );
}

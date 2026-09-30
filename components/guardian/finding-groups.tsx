"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";

import { FINDING_GROUPS } from "@/lib/types/guardian";

import { FindingNote } from "./finding-note";
import type { DisplayFinding } from "./guardian-model";

/**
 * Seller finding groups (FR-053, US5): "Perlu kamu cek" first, then "Sudah
 * dirapikan otomatis" and "Perlu dibuat ulang". There is no dismiss control:
 * BLOCKER findings on the returned image always stay listed (FR-057). Notes
 * with a region highlight their red-pen outline.
 */
export function FindingGroups({
  items,
  active,
  onSelect,
}: {
  items: DisplayFinding[];
  active: number | null;
  onSelect: (n: number) => void;
}) {
  const t = useTranslations("guardian");
  const uid = useId();
  if (items.length === 0) {
    return <p className="text-body text-neutral-fg2">{t("report.none")}</p>;
  }
  return (
    <div className="flex flex-col gap-4">
      {FINDING_GROUPS.map((group) => {
        const list = items.filter((item) => item.group === group);
        if (list.length === 0) return null;
        const headingId = `${uid}-${group}`;
        return (
          <section key={group} aria-labelledby={headingId} className="flex flex-col gap-2">
            <div className="flex flex-col gap-0.5">
              <h3 id={headingId} className="text-body font-semibold text-neutral-fg1">
                {t(`groups.${group}`)}{" "}
                <span className="font-normal text-neutral-fg3 tabular-nums">({list.length})</span>
              </h3>
              <p className="text-caption text-neutral-fg3">{t(`groups.${group}Hint`)}</p>
            </div>
            <ol className="flex flex-col gap-2">
              {list.map((item) => (
                <li key={item.n}>
                  <FindingNote item={item} active={active === item.n} onSelect={onSelect} />
                </li>
              ))}
            </ol>
          </section>
        );
      })}
    </div>
  );
}

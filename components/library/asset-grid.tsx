"use client";

import { useMemo, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import {
  type AssetGroup,
  isLibraryCategory,
  LIBRARY_CATEGORIES,
  type LibraryAssetSummary,
  type LibraryCategory,
  type ListAssetsQuery,
} from "@/lib/actions/library/library.types";
import { localizeError } from "@/lib/i18n/error-message";

import { AssetCard } from "./asset-card";

const GRID =
  "grid grid-cols-2 gap-x-3 gap-y-5 sm:grid-cols-3 md:gap-x-4 lg:grid-cols-4 xl:grid-cols-5 min-[87.5rem]:grid-cols-6";

/**
 * Paged grid of thumbnails (FR-031, US6-5). With `grouped`, tiles are shown
 * under category headings with the counts reported by the api.
 */
export function AssetGrid({
  initialItems,
  initialCursor,
  groups,
  query,
  grouped,
  showTips = false,
}: {
  initialItems: LibraryAssetSummary[];
  initialCursor: string | null;
  groups?: AssetGroup[] | null;
  query: ListAssetsQuery;
  grouped: boolean;
  showTips?: boolean;
}) {
  const t = useTranslations("library");
  const te = useTranslations("errors");
  const [items, setItems] = useState(initialItems);
  const [cursor, setCursor] = useState(initialCursor);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function loadMore() {
    if (!cursor) return;
    setError(null);
    startTransition(async () => {
      const result = await listLibraryAssets({ ...query, cursor });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setItems((current) => {
        const seen = new Set(current.map((item) => item.id));
        return [
          ...current,
          ...result.data.items.filter((i) => !seen.has(i.id)),
        ];
      });
      setCursor(result.data.nextCursor ?? null);
    });
  }

  const sections = useMemo(() => {
    if (!grouped) return null;
    const counts = new Map((groups ?? []).map((g) => [g.key, g.count]));
    const byCategory = new Map<LibraryCategory, LibraryAssetSummary[]>();
    for (const item of items) {
      const key = isLibraryCategory(item.category) ? item.category : "other";
      byCategory.set(key, [...(byCategory.get(key) ?? []), item]);
    }
    return LIBRARY_CATEGORIES.filter((key) => byCategory.has(key)).map(
      (key) => ({
        key,
        items: byCategory.get(key) ?? [],
        count: counts.get(key) ?? byCategory.get(key)?.length ?? 0,
      }),
    );
  }, [grouped, groups, items]);

  return (
    <div className="flex flex-col gap-8">
      {sections ? (
        sections.map((section) => (
          <section
            key={section.key}
            aria-labelledby={`library-group-${section.key}`}
          >
            <h2
              id={`library-group-${section.key}`}
              className="mb-3 flex items-baseline gap-2 text-title3 text-neutral-fg1"
            >
              {t(`category.${section.key}`)}
              <span className="font-sans text-caption font-medium tracking-normal text-neutral-fg3 tabular-nums">
                {t("count", { count: section.count })}
              </span>
            </h2>
            <ul className={GRID}>
              {section.items.map((asset) => (
                <li key={asset.id} className="flex">
                  <AssetCard
                    asset={asset}
                    className="w-full"
                    showTip={showTips}
                  />
                </li>
              ))}
            </ul>
          </section>
        ))
      ) : (
        <ul className={GRID}>
          {items.map((asset) => (
            <li key={asset.id} className="flex">
              <AssetCard asset={asset} className="w-full" showTip={showTips} />
            </li>
          ))}
        </ul>
      )}
      {error ? (
        <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
      ) : null}
      {cursor ? (
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="w-full sm:w-auto sm:self-center"
          disabled={pending}
          onClick={loadMore}
        >
          {pending ? t("loading") : t("loadMore")}
        </Button>
      ) : null}
    </div>
  );
}

"use client";

import { useState, useTransition } from "react";

import Link from "next/link";

import { Search } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  isLibraryCategory,
  type SimilarResult,
} from "@/lib/actions/library/library.types";
import { findSimilarLibraryAssets } from "@/lib/actions/library/similar.actions";
import { localizeError } from "@/lib/i18n/error-message";

import { AssetThumb } from "./asset-thumb";

/** "Mirip ini" (FR-045, US7): up to 12 assets of the active tenant. */
export function SimilarStrip({
  assetId,
  available,
}: {
  assetId: string;
  /** False for quarantined, deleted or unprocessed assets. */
  available: boolean;
}) {
  const t = useTranslations("library");
  const te = useTranslations("errors");
  const [result, setResult] = useState<SimilarResult | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function load() {
    setError(null);
    startTransition(async () => {
      const response = await findSimilarLibraryAssets(assetId, { limit: 12 });
      if (!response.ok) {
        setError(response.error);
        return;
      }
      setResult(response.data);
    });
  }

  if (!available) {
    return (
      <p className="text-body text-neutral-fg2">{t("similar.unavailable")}</p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {!result ? (
        <Button
          type="button"
          variant="secondary"
          className="w-full sm:w-auto sm:self-start"
          disabled={pending}
          onClick={load}
        >
          <Search aria-hidden />
          {pending ? t("similar.loading") : t("similar.show")}
        </Button>
      ) : null}
      {error ? (
        <MessageBar
          intent={error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"}
        >
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      {result?.mode === "text_only" ? (
        <MessageBar intent="info">{t("similar.textOnly")}</MessageBar>
      ) : null}
      {result && result.items.length === 0 ? (
        <p className="text-body text-neutral-fg2">{t("similar.empty")}</p>
      ) : null}
      {result && result.items.length > 0 ? (
        <ul
          className="-mx-1 flex snap-x scrollbar-thin gap-3 overflow-x-auto px-1 pb-2"
          aria-label={t("similar.title")}
        >
          {result.items.map((item) => {
            const category = isLibraryCategory(item.category)
              ? item.category
              : "other";
            const categoryLabel = t(`category.${category}`);
            const name = item.productName?.trim() || categoryLabel;
            const percent =
              typeof item.score === "number" &&
              item.score >= 0 &&
              item.score <= 1
                ? Math.round(item.score * 100)
                : null;
            return (
              <li key={item.id} className="w-36 shrink-0 snap-start sm:w-40">
                <Link
                  href={`/app/library/${item.id}`}
                  aria-label={t("open", { name })}
                  className="group flex flex-col gap-1.5 rounded-lg outline-hidden focus-ring"
                >
                  <div className="overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-90 motion-reduce:transition-none">
                    <AssetThumb
                      src={item.thumb}
                      alt={t("cardAlt", { category: categoryLabel, name })}
                      hiddenLabel={t("hiddenThumb")}
                      missingLabel={t("noThumb")}
                      checkerboard={category === "logo"}
                    />
                  </div>
                  <span className="truncate px-0.5 text-body font-semibold text-neutral-fg1 group-hover:underline">
                    {name}
                  </span>
                  <span className="px-0.5 text-caption text-neutral-fg3 tabular-nums">
                    {percent !== null
                      ? t("similar.match", { percent })
                      : categoryLabel}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}

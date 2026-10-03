"use client";

import { useEffect, useRef, useState, useTransition } from "react";

import Link from "next/link";

import { Search } from "lucide-react";
import { useTranslations } from "next-intl";

import { AssetThumb } from "@/components/library/asset-thumb";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { Tag } from "@/components/ui/tag";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { findSimilarCampaignAssets } from "@/lib/actions/campaign-library/similar.actions";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { localizeError } from "@/lib/i18n/error-message";
import { campaignHref } from "@/lib/nav/seller-menu";
import {
  SIMILAR_REASONS,
  SIMILAR_SCOPES,
  type SimilarItem,
  type SimilarPage,
  type SimilarScope,
} from "@/lib/types/campaign-library";
import { cn } from "@/lib/utils";

import { channelName } from "./campaign-meta";

function itemHref(item: SimilarItem): string {
  if (item.kind === "approved_campaign" && item.campaignId)
    return campaignHref(item.campaignId);
  return `/app/library/${encodeURIComponent(item.assetId)}`;
}

/**
 * "Mirip ini" (FR-038, US4 scenario 1): up to 12 approved campaign assets
 * with localized reasons; the scope can switch to library photos.
 */
export function SimilarStrip({
  assetId,
  labels,
  autoStart = false,
}: {
  /** Approved composed asset the search starts from. */
  assetId: string;
  labels: CampaignLabels;
  /** Search right away (the caller already showed a "Mirip ini" action). */
  autoStart?: boolean;
}) {
  const t = useTranslations("campaignLibrary");
  const te = useTranslations("errors");
  const [scope, setScope] = useState<SimilarScope>("approved");
  const [results, setResults] = useState<
    Partial<Record<SimilarScope, SimilarPage>>
  >({});
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const result = results[scope] ?? null;

  function load(next: SimilarScope) {
    setScope(next);
    setError(null);
    if (results[next]) return;
    startTransition(async () => {
      const response = await findSimilarCampaignAssets({
        assetId,
        scope: next,
        topK: 12,
      });
      if (!response.ok) {
        setError(response.error);
        return;
      }
      setResults((current) => ({ ...current, [next]: response.data }));
    });
  }

  const autoStarted = useRef(false);
  useEffect(() => {
    if (!autoStart || autoStarted.current) return;
    autoStarted.current = true;
    load("approved");
  }, [autoStart]);

  const started = Object.keys(results).length > 0 || pending || error !== null;

  return (
    <section aria-label={t("similar.title")} className="flex flex-col gap-3">
      {!started ? (
        <Button
          type="button"
          variant="outline"
          className="min-h-11 self-start"
          onClick={() => load("approved")}
        >
          <Search aria-hidden />
          {t("similar.action")}
        </Button>
      ) : (
        <div
          role="group"
          aria-label={t("similar.scopeLabel")}
          className="flex self-start overflow-hidden rounded-sm border border-neutral-stroke1"
        >
          {SIMILAR_SCOPES.map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={scope === id}
              onClick={() => load(id)}
              className={cn(
                "inline-flex min-h-11 items-center px-3 text-body outline-hidden focus-ring transition-colors duration-100",
                scope === id
                  ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
                  : "bg-card text-neutral-fg2 hover:bg-subtle-hover active:bg-subtle-pressed",
              )}
            >
              {t(`similar.scope.${id}`)}
            </button>
          ))}
        </div>
      )}

      {pending ? (
        <p role="status" className="text-body text-neutral-fg2">
          {t("similar.loading")}
        </p>
      ) : null}
      {error ? (
        <MessageBar
          intent={error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"}
        >
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      {result?.fallback === "text_only" ? (
        <MessageBar intent="info">{t("similar.textOnly")}</MessageBar>
      ) : null}
      {result && !pending && result.items.length === 0 ? (
        <p className="text-body text-neutral-fg2">{t("similar.empty")}</p>
      ) : null}
      {result && result.items.length > 0 ? (
        <ul className="-mx-1 flex snap-x scrollbar-thin gap-3 overflow-x-auto px-1 pb-2">
          {result.items.map((item) => {
            const reasons = item.reasons.filter((r) =>
              (SIMILAR_REASONS as readonly string[]).includes(r),
            );
            const alt = item.altText.trim() || t("similar.itemAlt");
            return (
              <li
                key={item.assetId}
                className="w-36 shrink-0 snap-start sm:w-40"
              >
                <Link
                  href={itemHref(item)}
                  aria-label={`${item.kind === "approved_campaign" ? t("similar.openCampaign") : t("similar.openAsset")}: ${alt}`}
                  className="flex h-full flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card outline-hidden focus-ring transition-colors duration-100 hover:border-border-strong active:bg-neutral-bg2"
                >
                  <AssetThumb
                    src={item.url}
                    alt={alt}
                    hiddenLabel={t("card.noCover")}
                  />
                  <div className="flex flex-col gap-1 p-2">
                    <span className="truncate text-caption font-semibold text-neutral-fg1">
                      {item.channelId
                        ? channelName(labels, item.channelId)
                        : t(`similar.kind.${item.kind}`)}
                    </span>
                    {reasons.length > 0 ? (
                      <ul
                        aria-label={t("similar.reasonsLabel")}
                        className="flex flex-wrap gap-1"
                      >
                        {reasons.map((reason) => (
                          <li key={reason}>
                            <Tag variant="brand">{t(`reasons.${reason}`)}</Tag>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      ) : null}
    </section>
  );
}

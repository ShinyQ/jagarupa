import { useTranslations } from "next-intl";
import Link from "next/link";

import { Copy, Scissors, Users } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  isLibraryCategory,
  type LibraryAssetSummary,
  type QualityBand,
} from "@/lib/actions/library/library.types";
import { cn } from "@/lib/utils";

import { AssetThumb } from "./asset-thumb";
import { QualityBadge } from "./quality-badge";

const QUIET_STATUSES = new Set(["ready", "duplicate"]);

function isBand(value: unknown): value is QualityBand {
  return value === "good" || value === "fair" || value === "poor";
}

/** One library tile: thumbnail and status badges, links to the detail (FR-031). */
export function AssetCard({
  asset,
  className,
  showTip = false,
}: {
  asset: LibraryAssetSummary;
  className?: string;
  /** Show the top retake tip under the tile (retake filter, US2-4). */
  showTip?: boolean;
}) {
  const t = useTranslations("library");
  const category = isLibraryCategory(asset.category) ? asset.category : "other";
  const categoryLabel = t(`category.${category}`);
  const name = asset.productName?.trim() || categoryLabel;
  const quarantined = asset.status === "quarantined";
  const peopleCount = asset.peopleCount ?? 0;
  const needsConsent =
    asset.consent === "unknown" || asset.consent === "declined";
  const tipKey =
    showTip && asset.topTipId ? `tip.${asset.topTipId}.title` : null;

  return (
    <Link
      href={`/app/library/${asset.id}`}
      aria-label={t("open", { name })}
      className={cn(
        "group flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card outline-hidden focus-ring transition-colors duration-150 ease-fluent hover:border-border-strong active:bg-neutral-bg2 motion-reduce:transition-none",
        className,
      )}
    >
      <AssetThumb
        src={asset.thumb}
        alt={t("cardAlt", { category: categoryLabel, name })}
        hidden={quarantined}
        hiddenLabel={t("hiddenThumb")}
                    missingLabel={t("noThumb")}
        checkerboard={category === "logo"}
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5 p-2">
        <p className="truncate text-body font-semibold text-neutral-fg1">
          {name}
        </p>
        <p className="truncate text-caption text-neutral-fg3">
          {asset.variant ? `${categoryLabel} · ${asset.variant}` : categoryLabel}
        </p>
        <div className="flex flex-wrap gap-1">
          {!QUIET_STATUSES.has(asset.status) ? (
            <Badge
              appearance="tint"
              color={
                asset.status === "failed" || quarantined
                  ? "danger"
                  : asset.status === "needs_review"
                    ? "warning"
                    : "informative"
              }
              size="sm"
            >
              {t.has(`status.${asset.status}`)
                ? t(`status.${asset.status}`)
                : asset.status}
            </Badge>
          ) : null}
          {isBand(asset.qualityBand) ? (
            <QualityBadge band={asset.qualityBand} />
          ) : null}
          {asset.duplicateCount > 0 ? (
            <Badge appearance="tint" color="neutral" size="sm">
              <Copy aria-hidden strokeWidth={1.5} className="size-3" />
              {t("badge.duplicates", { count: asset.duplicateCount })}
            </Badge>
          ) : null}
          {peopleCount > 0 || needsConsent ? (
            <Badge
              appearance="tint"
              color={needsConsent ? "warning" : "neutral"}
              size="sm"
            >
              <Users aria-hidden strokeWidth={1.5} className="size-3" />
              {peopleCount > 0
                ? t("badge.people", { count: peopleCount })
                : null}
              {needsConsent ? (
                <span>{t(`consent.status.${asset.consent}`)}</span>
              ) : null}
            </Badge>
          ) : null}
          {asset.cutoutStatus === "ready" ? (
            <Badge appearance="tint" color="brand" size="sm">
              <Scissors aria-hidden strokeWidth={1.5} className="size-3" />
              {t("badge.cutout")}
            </Badge>
          ) : asset.cutoutStatus === "needs_review" ||
            asset.cutoutStatus === "failed" ? (
            <Badge appearance="tint" color="warning" size="sm">
              <Scissors aria-hidden strokeWidth={1.5} className="size-3" />
              {t(`cutout.status.${asset.cutoutStatus}`)}
            </Badge>
          ) : null}
        </div>
        {tipKey && t.has(tipKey) ? (
          <p className="text-caption text-neutral-fg2">{t(tipKey)}</p>
        ) : null}
      </div>
    </Link>
  );
}

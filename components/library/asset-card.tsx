import Link from "next/link";

import { Copy, Scissors, Users } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import {
  isLibraryCategory,
  type LibraryAssetSummary,
  type QualityBand,
} from "@/lib/actions/library/library.types";
import { cn } from "@/lib/utils";

import { AssetThumb } from "./asset-thumb";
import { PhotoPill, PhotoPills, type PhotoPillTone } from "./photo-pill";

const QUIET_STATUSES = new Set(["ready", "duplicate"]);

const BAND_TONE: Record<QualityBand, PhotoPillTone> = {
  good: "ok",
  fair: "review",
  poor: "blocked",
};

function isBand(value: unknown): value is QualityBand {
  return value === "good" || value === "fair" || value === "poor";
}

/**
 * One library tile (FR-031): the square photo leads, with status and quality
 * as solid pills on the photo and a quiet caption under it. Links to the
 * detail.
 */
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
  const showStatus = !QUIET_STATUSES.has(asset.status);
  const band = isBand(asset.qualityBand) ? asset.qualityBand : null;
  const cutoutFlag =
    asset.cutoutStatus === "needs_review" || asset.cutoutStatus === "failed";

  return (
    <Link
      href={`/app/library/${asset.id}`}
      aria-label={t("open", { name })}
      className={cn(
        "group flex flex-col gap-2 rounded-lg outline-hidden focus-ring",
        className,
      )}
    >
      <div className="relative overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-90 group-active:opacity-80 motion-reduce:transition-none">
        <AssetThumb
          src={asset.thumb}
          alt={t("cardAlt", { category: categoryLabel, name })}
          hidden={quarantined}
          hiddenLabel={t("hiddenThumb")}
          missingLabel={t("noThumb")}
          checkerboard={category === "logo"}
        />
        {showStatus || band ? (
          <PhotoPills>
            {showStatus ? (
              <PhotoPill
                tone={
                  asset.status === "failed" || quarantined
                    ? "blocked"
                    : asset.status === "needs_review"
                      ? "review"
                      : "info"
                }
              >
                {t.has(`status.${asset.status}`)
                  ? t(`status.${asset.status}`)
                  : asset.status}
              </PhotoPill>
            ) : null}
            {band ? (
              <PhotoPill
                tone={BAND_TONE[band]}
                aria-label={t("band.label", { band: t(`band.${band}`) })}
              >
                {t(`band.${band}`)}
              </PhotoPill>
            ) : null}
          </PhotoPills>
        ) : null}
      </div>
      <div className="flex min-w-0 flex-col gap-0.5 px-0.5">
        <p className="truncate text-body font-semibold text-neutral-fg1 group-hover:underline">
          {name}
        </p>
        <p className="truncate text-caption text-neutral-fg3">
          {asset.variant
            ? `${categoryLabel} · ${asset.variant}`
            : categoryLabel}
        </p>
        {asset.duplicateCount > 0 ||
        peopleCount > 0 ||
        needsConsent ||
        asset.cutoutStatus === "ready" ||
        cutoutFlag ? (
          <ul className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-caption text-neutral-fg2 [&_svg]:size-3.5 [&_svg]:shrink-0">
            {asset.duplicateCount > 0 ? (
              <li className="inline-flex items-center gap-1">
                <Copy aria-hidden strokeWidth={ICON_STROKE} />
                {t("badge.duplicates", { count: asset.duplicateCount })}
              </li>
            ) : null}
            {peopleCount > 0 || needsConsent ? (
              <li
                className={cn(
                  "inline-flex items-center gap-1",
                  needsConsent && "font-semibold text-status-warning-fg",
                )}
              >
                <Users aria-hidden strokeWidth={ICON_STROKE} />
                {peopleCount > 0
                  ? t("badge.people", { count: peopleCount })
                  : null}
                {needsConsent ? (
                  <span>{t(`consent.status.${asset.consent}`)}</span>
                ) : null}
              </li>
            ) : null}
            {asset.cutoutStatus === "ready" ? (
              <li className="inline-flex items-center gap-1">
                <Scissors aria-hidden strokeWidth={ICON_STROKE} />
                {t("badge.cutout")}
              </li>
            ) : cutoutFlag ? (
              <li className="inline-flex items-center gap-1 font-semibold text-status-warning-fg">
                <Scissors aria-hidden strokeWidth={ICON_STROKE} />
                {t(`cutout.status.${asset.cutoutStatus}`)}
              </li>
            ) : null}
          </ul>
        ) : null}
        {tipKey && t.has(tipKey) ? (
          <p className="mt-1 rounded-md bg-status-warning-bg px-2 py-1 text-caption text-status-warning-fg">
            {t(tipKey)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}

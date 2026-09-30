import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type {
  AssetQuality,
  QualityBand,
} from "@/lib/actions/library/library.types";
import { cn } from "@/lib/utils";

const BAND_COLOR: Record<QualityBand, BadgeColor> = {
  good: "success",
  fair: "warning",
  poor: "danger",
};

/** Quality band as text plus tint, never color alone (FR-030). */
export function QualityBadge({
  band,
  className,
}: {
  band: QualityBand;
  className?: string;
}) {
  const t = useTranslations("library.band");
  return (
    <Badge
      appearance="tint"
      color={BAND_COLOR[band]}
      className={className}
      aria-label={t("label", { band: t(band) })}
    >
      {t(band)}
    </Badge>
  );
}

const SUB_SCORES = ["blur", "exposure", "resolution", "framing"] as const;

/** Score and the four sub-scores with thin bars (US2-1). */
export function QualitySubScores({
  quality,
  className,
}: {
  quality: AssetQuality;
  className?: string;
}) {
  const t = useTranslations("library.detail");
  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <div className="flex flex-wrap items-center gap-2">
        <QualityBadge band={quality.band} />
        <span className="text-body text-neutral-fg2 tabular-nums">
          {t("score", { score: quality.score })}
        </span>
      </div>
      <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {SUB_SCORES.map((key) => {
          const value = Math.max(0, Math.min(100, quality[key] ?? 0));
          return (
            <div key={key} className="flex flex-col gap-1">
              <div className="flex items-center justify-between text-caption">
                <dt className="text-neutral-fg2">{t(`sub.${key}`)}</dt>
                <dd className="font-mono text-neutral-fg1 tabular-nums">
                  {value}
                </dd>
              </div>
              <div
                aria-hidden
                className="h-1 w-full overflow-hidden rounded-full bg-neutral-bg6"
              >
                <div
                  className={cn(
                    "h-full rounded-full",
                    value >= 70
                      ? "bg-success"
                      : value >= 50
                        ? "bg-status-warning-strong"
                        : "bg-status-danger-strong",
                  )}
                  style={{ width: `${value}%` }}
                />
              </div>
            </div>
          );
        })}
      </dl>
    </div>
  );
}

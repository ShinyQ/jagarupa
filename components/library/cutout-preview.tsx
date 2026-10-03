import { Scissors } from "lucide-react";
import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type {
  AssetCutout,
  CutoutStatus,
} from "@/lib/actions/library/library.types";
import { cn } from "@/lib/utils";

import { Checkerboard } from "./asset-thumb";

const STATUS_COLOR: Record<CutoutStatus, BadgeColor> = {
  none: "neutral",
  ready: "success",
  needs_review: "warning",
  failed: "danger",
};

/** Product cutout on a checkerboard with status and reasons (FR-021, US4). */
export function CutoutPreview({
  cutout,
  src,
  name,
  className,
}: {
  cutout: AssetCutout;
  src?: string | null;
  name: string;
  className?: string;
}) {
  const t = useTranslations("library.cutout");
  const status: CutoutStatus = STATUS_COLOR[cutout.status]
    ? cutout.status
    : "none";
  const ratio =
    typeof cutout.foregroundRatio === "number"
      ? Math.round(cutout.foregroundRatio * 100)
      : null;

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <div className="flex flex-wrap items-center gap-2">
        <Badge appearance="tint" color={STATUS_COLOR[status]}>
          <Scissors
            aria-hidden
            strokeWidth={ICON_STROKE}
            className="size-3.5"
          />
          {t(`status.${status}`)}
        </Badge>
        {ratio !== null ? (
          <span className="text-caption text-neutral-fg3 tabular-nums">
            {t("ratio", { percent: ratio })}
          </span>
        ) : null}
      </div>
      {status === "none" ? (
        <p className="text-body text-neutral-fg2">{t("none")}</p>
      ) : (
        <>
          {src ? (
            <div className="relative aspect-square w-full max-w-sm overflow-hidden rounded-lg border border-neutral-stroke2">
              <Checkerboard />
              <img
                src={src}
                alt={t("alt", { name })}
                loading="lazy"
                decoding="async"
                referrerPolicy="no-referrer"
                className="relative size-full object-contain"
              />
            </div>
          ) : null}
          <p className="text-caption text-neutral-fg3">{t("description")}</p>
          {cutout.reasons?.length ? (
            <div>
              <p className="text-body font-semibold text-neutral-fg1">
                {t("reasonsTitle")}
              </p>
              <ul className="mt-1 list-disc pl-5 text-body text-neutral-fg2">
                {cutout.reasons.map((reason) => (
                  <li key={reason}>
                    {t.has(`reason.${reason}`) ? t(`reason.${reason}`) : reason}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}

"use client";

import { useTranslations } from "next-intl";

import { Check, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { formatRatio, passesAA } from "@/lib/brand/contrast";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * WCAG contrast result for a text and background pair (FR-032). `compact`
 * fits narrow swatch cards: icon and ratio visible, the verdict as a tooltip
 * and screen reader text.
 */
export function ContrastBadge({
  ratio,
  showHint = false,
  compact = false,
}: {
  ratio: number | null;
  showHint?: boolean;
  compact?: boolean;
}) {
  const t = useTranslations("brand.contrast");
  if (ratio === null) return null;
  const pass = passesAA(ratio);
  const Icon = pass ? Check : TriangleAlert;
  const verdict = pass ? t("pass") : t("fail");
  if (compact) {
    return (
      <Badge
        appearance="tint"
        color={pass ? "success" : "warning"}
        size="sm"
        title={`${t("ratio", { ratio: formatRatio(ratio) })}, ${verdict}`}
      >
        <Icon aria-hidden strokeWidth={ICON_STROKE} />
        <span className="tabular-nums">{`${formatRatio(ratio)}:1`}</span>
        <span className="sr-only">{verdict}</span>
      </Badge>
    );
  }
  return (
    <span className="inline-flex flex-col gap-1">
      <Badge appearance="tint" color={pass ? "success" : "warning"} size="default">
        <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-3" />
        <span className="tabular-nums">{t("ratio", { ratio: formatRatio(ratio) })}</span>
        <span>{verdict}</span>
      </Badge>
      {showHint && !pass ? (
        <span className="text-caption text-neutral-fg2">{t("failHint")}</span>
      ) : null}
    </span>
  );
}

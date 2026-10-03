"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { SectionState } from "@/lib/actions/brand/brand.types";

/**
 * Regeneration drafts mark sections that differ from the active version and
 * offer "Pakai yang lama" (FR-041).
 */
export function DiffMarker({
  state,
  regeneration,
  onKeepOld,
  pending,
}: {
  state: SectionState | undefined;
  regeneration: boolean;
  onKeepOld?: () => void;
  pending?: boolean;
}) {
  const t = useTranslations("brand.diff");
  if (!state || !regeneration) return null;
  if (state.provenance === "kept_from_active") {
    return (
      <Badge appearance="outline" color="neutral" size="default">
        {t("kept")}
      </Badge>
    );
  }
  if (!state.changedFromActive) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Badge appearance="tint" color="informative" size="default" title={t("changedHint")}>
        {t("changed")}
      </Badge>
      {onKeepOld ? (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="min-h-11"
          disabled={pending}
          onClick={onKeepOld}
        >
          {t("keepOld")}
        </Button>
      ) : null}
    </span>
  );
}

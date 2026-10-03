"use client";

import { Palette, Pencil } from "lucide-react";

import { PresetPicker } from "@/components/campaign/preset-picker";
import { useCampaignText } from "@/components/campaign/use-campaign-text";
import { useEngineText } from "@/components/images/use-engine-text";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import type { PresetOption } from "@/lib/types/campaign";
import type { SeriesLook } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type LookChoice = { presetId: string; useStorePhotos: boolean };

/**
 * "Tampilan seri" (FR-014): one style preset and the store photo toggle for
 * every item of the plan. On a plan it is a summary with "Ubah tampilan".
 */
export function SeriesLookCard({
  presets,
  value,
  onChange,
  engine,
  look,
  onEdit,
  disabled = false,
}: {
  presets: PresetOption[];
  value: LookChoice;
  onChange?: (next: LookChoice) => void;
  engine?: string | null;
  /** Full plan look for the read-only summary (references, fallback). */
  look?: SeriesLook | null;
  /** Opens the series look editor (FR-032). */
  onEdit?: () => void;
  disabled?: boolean;
}) {
  const { t } = usePlannerText();
  const { presetLabel } = useCampaignText();
  const { engineLabel } = useEngineText();
  const editable = !!onChange;
  return (
    <section
      aria-labelledby="series-look"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex items-start gap-2">
        <Palette aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-5 shrink-0 text-brand-foreground" />
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id="series-look" className="text-subtitle font-semibold text-neutral-fg1">
            {t("look.title")}
          </h2>
          <p className="text-caption text-neutral-fg3">{t("look.hint")}</p>
        </div>
      </div>
      {editable ? (
        <>
          <PresetPicker
            presets={presets}
            value={value.presetId}
            onChange={(presetId) => onChange({ ...value, presetId })}
            disabled={disabled}
          />
          <Switch
            className="min-h-11"
            checked={value.useStorePhotos}
            disabled={disabled}
            label={t("look.storePhotos")}
            onChange={(e) => onChange({ ...value, useStorePhotos: e.target.checked })}
          />
          <p className="text-caption text-neutral-fg3">{t("look.storePhotosHint")}</p>
        </>
      ) : (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-body">
          <dt className="text-neutral-fg3">{t("look.preset")}</dt>
          <dd className="text-neutral-fg1">{presetLabel(value.presetId)}</dd>
          <dt className="text-neutral-fg3">{t("look.storePhotos")}</dt>
          <dd className="text-neutral-fg1">{value.useStorePhotos ? t("common.yes") : t("common.no")}</dd>
          {engine ? (
            <>
              <dt className="text-neutral-fg3">{t("look.engine")}</dt>
              <dd className="text-neutral-fg1">{engineLabel(engine)}</dd>
            </>
          ) : null}
          {look ? (
            <>
              <dt className="text-neutral-fg3">{t("look.fallback")}</dt>
              <dd className="text-neutral-fg1">{look.allowFallback ? t("common.yes") : t("common.no")}</dd>
              <dt className="text-neutral-fg3">{t("look.refs")}</dt>
              <dd className="text-neutral-fg1">
                {t("look.refsCount", { count: look.styleReferenceAssetIds?.length ?? 0 })}
              </dd>
            </>
          ) : null}
        </dl>
      )}
      {!editable && onEdit ? (
        <Button type="button" variant="outline" className="min-h-11 self-start" onClick={onEdit} disabled={disabled}>
          <Pencil aria-hidden />
          {t("look.edit")}
        </Button>
      ) : null}
    </section>
  );
}

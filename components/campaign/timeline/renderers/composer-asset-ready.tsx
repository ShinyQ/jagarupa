"use client";

import { AlertTriangle, CheckCircle2, MinusCircle } from "lucide-react";

import { PackPreview } from "@/components/listing-pack/pack-preview";
import { usePackText } from "@/components/listing-pack/use-pack-text";
import type { RunEvent } from "@/lib/actions/runs/runs.types";
import type { ComposerAssetReadyData } from "@/lib/types/listing-pack";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const ICON = {
  composed: { Icon: CheckCircle2, className: "text-status-success-fg" },
  blocked: { Icon: AlertTriangle, className: "text-status-warning-fg" },
  missing: { Icon: MinusCircle, className: "text-neutral-fg3" },
} as const;

/**
 * `composer.asset_ready` (009 R20): one channel file with its facts and a
 * small thumbnail through a preview read link fetched on demand.
 */
export function ComposerAssetReadyEvent({ event, runId }: { event: RunEvent; runId: string }) {
  const { t, channelLabel, missingReason } = usePackText();
  const data = event.data as unknown as ComposerAssetReadyData;
  const status = ICON[data.status] ? data.status : "missing";
  const { Icon, className } = ICON[status];
  const channel = channelLabel({ channelId: data.channelId, labelKey: `channels.label.${data.channelId}` });
  const meta: string[] = [];
  if (data.width && data.height && typeof data.bytes === "number") {
    meta.push(
      t("composer.facts", {
        width: data.width,
        height: data.height,
        kb: Math.max(1, Math.round(data.bytes / 1024)),
      }),
    );
  }
  if (status === "missing" && data.reasonCode) {
    meta.push(missingReason(data.reasonCode));
  }
  if (data.attempt && data.attempt > 1) meta.push(t("composer.attempt", { attempt: data.attempt }));

  return (
    <div className="flex items-start gap-2">
      <Icon aria-hidden strokeWidth={ICON_STROKE} className={`mt-0.5 size-4 shrink-0 ${className}`} />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <p>{t(`composer.assetReady.${status}`, { channel })}</p>
        {meta.length > 0 ? (
          <p className="text-caption text-neutral-fg3 tabular-nums">{meta.join(" \u00b7 ")}</p>
        ) : null}
        {status !== "missing" && data.composedAssetId && data.width && data.height ? (
          <PackPreview
            runId={runId}
            composedAssetId={data.composedAssetId}
            width={data.width}
            height={data.height}
            alt={t("composer.thumbAlt", { channel })}
            sizes="96px"
            className="w-28"
          />
        ) : null}
      </div>
    </div>
  );
}

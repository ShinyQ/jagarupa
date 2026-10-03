"use client";

import { useState } from "react";

import {
  FlaskConical,
  Images,
  type LucideIcon,
  Megaphone,
  Palette,
  Repeat,
  ScanSearch,
  Workflow,
} from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

import { type RunKindKey, runKindKey } from "./run-kind-label";

const KIND_ICON: Record<RunKindKey, LucideIcon> = {
  self_test: FlaskConical,
  library_ingest: Images,
  brand_kit: Palette,
  image_probe: ScanSearch,
  campaign: Megaphone,
  campaign_replay: Repeat,
  unknown: Workflow,
};

/** Sand tile with the kind icon; stands in when a run has no image. */
export function RunKindTile({ kind, className }: { kind: string; className?: string }) {
  const Icon = KIND_ICON[runKindKey(kind)];
  return (
    <span
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center rounded-lg bg-neutral-bg3 text-neutral-fg2",
        className,
      )}
    >
      <Icon strokeWidth={ICON_STROKE} className="size-6" />
    </span>
  );
}

/**
 * The run's hero image (4:5, cover) or the kind tile when there is none or the
 * short-lived read link has expired. Size it with a width class.
 */
export function RunThumb({
  kind,
  src,
  className,
  eager = false,
}: {
  kind: string;
  src?: string | null;
  className?: string;
  eager?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return <RunKindTile kind={kind} className={cn("aspect-[4/5]", className)} />;
  }
  return (
    <span
      aria-hidden
      className={cn(
        "block aspect-[4/5] shrink-0 overflow-hidden rounded-lg border border-neutral-stroke2 bg-neutral-bg3",
        className,
      )}
    >
      {/* Read links are short-lived blob URLs; next/image would cache them. */}
      <img
        src={src}
        alt=""
        loading={eager ? "eager" : "lazy"}
        decoding="async"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
        className="size-full object-cover"
      />
    </span>
  );
}

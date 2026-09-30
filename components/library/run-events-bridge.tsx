"use client";

import { useEffect, useRef } from "react";

import type { AssetProcessedData } from "@/lib/actions/library/library.types";
import { useRunEvents } from "@/lib/hooks/use-run-events";

/** Follows one extra ingest run (for example "Proses ulang") and reports processed assets. */
export function RunEventsBridge({
  runId,
  onProcessed,
}: {
  runId: string;
  onProcessed: (data: AssetProcessedData) => void;
}) {
  const { events } = useRunEvents(runId);
  const reported = useRef(new Set<number>());

  useEffect(() => {
    for (const event of events) {
      if (event.type !== "library.asset_processed") continue;
      if (reported.current.has(event.seq)) continue;
      reported.current.add(event.seq);
      onProcessed(event.data as unknown as AssetProcessedData);
    }
  }, [events, onProcessed]);

  return null;
}

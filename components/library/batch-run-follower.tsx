"use client";

import { useEffect } from "react";

import {
  type RunEventsState,
  useRunEvents,
} from "@/lib/hooks/use-run-events";

/**
 * Subscribes to the batch ingest run with `useRunEvents` (resumable SSE,
 * de-duplicated by seq) and feeds the state back to `useLibraryUpload`.
 */
export default function BatchRunFollower({
  runId,
  onState,
}: {
  runId: string;
  onState: (state: RunEventsState) => void;
}) {
  const state = useRunEvents(runId);
  useEffect(() => {
    onState(state);
  }, [state, onState]);
  return null;
}

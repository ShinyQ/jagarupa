"use client";

import { useEffect, useRef, useState } from "react";

import {
  RUN_EVENT_TYPES,
  type RunEvent,
  TERMINAL_EVENT_TYPES,
} from "@/lib/actions/runs/runs.types";

export type RunStreamStatus =
  "connecting" | "live" | "reconnecting" | "closed" | "error";

export type RunEventsState = {
  /** Events ordered by seq, without duplicates. */
  events: RunEvent[];
  lastSeq: number;
  status: RunStreamStatus;
  /** Set when the stream failed for good (for example 404 or 410). */
  errorCode: "NOT_FOUND" | "RUN_HISTORY_EXPIRED" | null;
};

const MAX_BACKOFF_MS = 15_000;

function parseEvent(raw: string): RunEvent | null {
  try {
    const parsed = JSON.parse(raw) as RunEvent;
    if (
      parsed?.v !== 1 ||
      typeof parsed.seq !== "number" ||
      !RUN_EVENT_TYPES.includes(parsed.type)
    ) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

/**
 * Subscribes to `/api/v1/runs/{id}/events` (BFF, resumable SSE). The browser
 * resends `Last-Event-ID` on its own reconnects (the api closes at about
 * 200 s); after a hard failure we reopen with `?lastEventId=`. Events are
 * de-duplicated by seq and the stream stops after a terminal event.
 */
export function useRunEvents(
  runId: string,
  { enabled = true }: { enabled?: boolean } = {},
): RunEventsState {
  const [state, setState] = useState<RunEventsState>({
    events: [],
    lastSeq: 0,
    status: enabled ? "connecting" : "closed",
    errorCode: null,
  });
  const seenRef = useRef<Set<number>>(new Set());
  const lastSeqRef = useRef(0);

  useEffect(() => {
    if (!enabled) return;
    let source: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let attempts = 0;
    let stopped = false;

    const stop = (status: RunStreamStatus) => {
      stopped = true;
      source?.close();
      setState((s) => ({ ...s, status }));
    };

    const onEvent = (message: MessageEvent<string>) => {
      const event = parseEvent(message.data);
      if (!event || seenRef.current.has(event.seq)) return;
      seenRef.current.add(event.seq);
      lastSeqRef.current = Math.max(lastSeqRef.current, event.seq);
      attempts = 0;
      setState((s) => ({
        ...s,
        status: "live",
        lastSeq: lastSeqRef.current,
        events: [...s.events, event].sort((a, b) => a.seq - b.seq),
      }));
      if (TERMINAL_EVENT_TYPES.includes(event.type)) stop("closed");
    };

    const open = () => {
      if (stopped) return;
      const base = `/api/v1/runs/${encodeURIComponent(runId)}/events`;
      const url =
        lastSeqRef.current > 0
          ? `${base}?lastEventId=${lastSeqRef.current}`
          : base;
      source = new EventSource(url);
      source.onopen = () => setState((s) => ({ ...s, status: "live" }));
      for (const type of RUN_EVENT_TYPES) {
        source.addEventListener(type, onEvent as EventListener);
      }
      source.onmessage = onEvent;
      source.onerror = () => {
        if (stopped || !source) return;
        if (source.readyState === EventSource.CONNECTING) {
          setState((s) => ({ ...s, status: "reconnecting" }));
          return;
        }
        // Closed for good by the browser (non-200 answer or network loss).
        source.close();
        void classifyFailure();
      };
    };

    const classifyFailure = async () => {
      try {
        const res = await fetch(
          `/api/v1/runs/${encodeURIComponent(runId)}/events?lastEventId=${lastSeqRef.current}`,
          { method: "GET", headers: { Accept: "text/event-stream" } },
        );
        if (res.status === 404 || res.status === 410) {
          await res.body?.cancel();
          setState((s) => ({
            ...s,
            errorCode: res.status === 404 ? "NOT_FOUND" : "RUN_HISTORY_EXPIRED",
          }));
          stop("error");
          return;
        }
        await res.body?.cancel();
      } catch {
        // Offline: keep retrying with backoff.
      }
      if (stopped) return;
      attempts += 1;
      setState((s) => ({ ...s, status: "reconnecting" }));
      const delay = Math.min(MAX_BACKOFF_MS, 1000 * 2 ** (attempts - 1));
      retryTimer = setTimeout(open, delay);
    };

    open();
    return () => {
      stopped = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
    };
  }, [runId, enabled]);

  return state;
}

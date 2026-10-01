"use client";

import { useEffect, useRef, useState } from "react";

import {
  EVAL_PROGRESS_EVENT_TYPES,
  EVAL_TERMINAL_STATES,
  type EvalProgressEvent,
  type EvalProgressEventType,
  type EvalRunState,
} from "@/lib/types/eval";

export type EvalStreamStatus =
  "connecting" | "live" | "reconnecting" | "closed" | "error";

export type EvalRunEventsState = {
  events: EvalProgressEvent[];
  status: EvalStreamStatus;
  /** Latest `eval.state` value seen on the stream. */
  state: string | null;
};

const MAX_BACKOFF_MS = 15_000;

function parse(type: string, raw: string): EvalProgressEvent | null {
  try {
    const data = JSON.parse(raw) as Partial<EvalProgressEvent> & { type?: string };
    const resolved = (EVAL_PROGRESS_EVENT_TYPES as readonly string[]).includes(type)
      ? (type as EvalProgressEventType)
      : (EVAL_PROGRESS_EVENT_TYPES as readonly string[]).includes(data?.type ?? "")
        ? (data.type as EvalProgressEventType)
        : null;
    if (!resolved || typeof data !== "object" || data === null) return null;
    return { ...data, type: resolved };
  } catch {
    return null;
  }
}

/**
 * Subscribes to `/api/v1/ops/eval/runs/{id}/events` (operator BFF, resumable
 * SSE). The browser resends `Last-Event-ID` on its own reconnects; after a hard
 * failure we reopen with `?lastEventId=`. Stops after a terminal `eval.state`.
 */
export function useEvalRunEvents(
  evalRunId: string,
  { enabled = true }: { enabled?: boolean } = {},
): EvalRunEventsState {
  const [state, setState] = useState<EvalRunEventsState>({
    events: [],
    status: enabled ? "connecting" : "closed",
    state: null,
  });
  const lastIdRef = useRef<string | null>(null);
  const seenRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (!enabled) return;
    let source: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let attempts = 0;
    let stopped = false;
    const base = `/api/v1/ops/eval/runs/${encodeURIComponent(evalRunId)}/events`;

    const stop = (status: EvalStreamStatus) => {
      stopped = true;
      source?.close();
      setState((s) => ({ ...s, status }));
    };

    const onEvent = (message: MessageEvent<string>) => {
      const event = parse(message.type, message.data);
      if (!event) return;
      if (message.lastEventId) {
        if (seenRef.current.has(message.lastEventId)) return;
        seenRef.current.add(message.lastEventId);
        lastIdRef.current = message.lastEventId;
      }
      attempts = 0;
      setState((s) => ({
        status: "live",
        events: [...s.events, event],
        state: event.type === "eval.state" && event.state ? event.state : s.state,
      }));
      if (
        event.type === "eval.state" &&
        EVAL_TERMINAL_STATES.includes(event.state as EvalRunState)
      ) {
        stop("closed");
      }
    };

    const open = () => {
      if (stopped) return;
      const lastId = lastIdRef.current;
      source = new EventSource(
        lastId && /^\d{1,12}$/.test(lastId)
          ? `${base}?lastEventId=${lastId}`
          : base,
      );
      source.onopen = () => setState((s) => ({ ...s, status: "live" }));
      for (const type of EVAL_PROGRESS_EVENT_TYPES) {
        source.addEventListener(type, onEvent as EventListener);
      }
      source.onmessage = onEvent;
      source.onerror = () => {
        if (stopped || !source) return;
        if (source.readyState === EventSource.CONNECTING) {
          setState((s) => ({ ...s, status: "reconnecting" }));
          return;
        }
        source.close();
        void retry();
      };
    };

    const retry = async () => {
      try {
        const res = await fetch(base, {
          method: "GET",
          headers: { Accept: "text/event-stream" },
        });
        await res.body?.cancel();
        if (res.status === 403 || res.status === 404 || res.status === 410) {
          stop("error");
          return;
        }
      } catch {
        // Offline: keep retrying with backoff.
      }
      if (stopped) return;
      attempts += 1;
      setState((s) => ({ ...s, status: "reconnecting" }));
      retryTimer = setTimeout(open, Math.min(MAX_BACKOFF_MS, 1000 * 2 ** (attempts - 1)));
    };

    open();
    return () => {
      stopped = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
    };
  }, [evalRunId, enabled]);

  return state;
}

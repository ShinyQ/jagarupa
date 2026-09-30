"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  ASK_HISTORY_MAX,
  ASK_QUESTION_MAX,
  type AskCitation,
  type AskNoticeCode,
  type AskTurn,
  type PlaybookAskEvent,
  type PlaybookAskRequest,
  RULE_ID_PATTERN,
} from "@/lib/types/rules";

/** BFF streaming route (transport only) in front of POST /api/v1/playbook/ask. */
export const PLAYBOOK_ASK_URL = "/api/v1/playbook/ask";
/** The api ends every answer within 90 s (ASK_TIMEOUT); a little slack for the close. */
const CLIENT_TIMEOUT_MS = 95_000;
const HISTORY_TEXT_MAX = 4000;
const CITE_MARKER = /\{\{cite:\d{1,3}\}\}/g;

export type AskMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  ruleId: string | null;
  status: "streaming" | "done" | "error" | "stopped";
  citations: AskCitation[];
  mode: "agent" | "direct" | null;
  uncited: boolean | null;
  notices: AskNoticeCode[];
  searching: boolean;
  toolRefused: boolean;
  errorCode: string | null;
  retryable: boolean;
  retryAfterSeconds: number | null;
};

let counter = 0;
function nextId(): string {
  counter += 1;
  return `m${Date.now().toString(36)}${counter}`;
}

function toHistory(messages: AskMessage[]): AskTurn[] {
  return messages
    .filter((m) => m.status === "done" && m.text.trim())
    .map((m) => ({
      role: m.role,
      text: m.text.replace(CITE_MARKER, "").trim().slice(0, HISTORY_TEXT_MAX),
    }))
    .filter((m) => m.text.length > 0)
    .slice(-ASK_HISTORY_MAX);
}

function parseEvent(block: string): PlaybookAskEvent | null {
  const data: string[] = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
  }
  if (data.length === 0) return null;
  try {
    const parsed = JSON.parse(data.join("\n")) as PlaybookAskEvent;
    return parsed && typeof parsed.type === "string" && parsed.data
      ? parsed
      : null;
  } catch {
    return null;
  }
}

function retryAfterFrom(details: unknown): number | null {
  const value = (details as Record<string, unknown> | undefined)
    ?.retryAfterSeconds;
  return typeof value === "number" && value >= 0 ? Math.ceil(value) : null;
}

/**
 * "Tanya aturan" client (FR-077, FR-078, FR-083): POSTs a question to the BFF
 * streaming route and reads the SSE answer over `fetch`. The conversation
 * lives only in this tab's state (never stored); at most the last 6 turns go
 * back as history. Streams are not resumable: a dropped stream ends the turn.
 */
export function usePlaybookAsk(locale: "id" | "en") {
  const [messages, setMessages] = useState<AskMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);
  const messagesRef = useRef<AskMessage[]>([]);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const patchAnswer = useCallback(
    (id: string, update: (m: AskMessage) => AskMessage) => {
      setMessages((list) => list.map((m) => (m.id === id ? update(m) : m)));
    },
    [],
  );

  const ask = useCallback(
    async (rawQuestion: string, rawRuleId: string | null = null) => {
      const question = rawQuestion.trim();
      if (
        !question ||
        question.length > ASK_QUESTION_MAX ||
        controllerRef.current
      )
        return;
      const ruleId =
        rawRuleId && RULE_ID_PATTERN.test(rawRuleId) ? rawRuleId : null;
      const previous = messagesRef.current.filter((m) => m.status === "done");
      // A question whose answer failed is not history (a retry asks it again).
      while (previous.at(-1)?.role === "user") previous.pop();
      previous.splice(0, Math.max(0, previous.length - ASK_HISTORY_MAX));
      const body: PlaybookAskRequest = {
        question,
        history: toHistory(previous),
        locale,
        ruleId,
      };

      const base = {
        ruleId,
        citations: [],
        mode: null,
        uncited: null,
        notices: [],
        searching: false,
        toolRefused: false,
        errorCode: null,
        retryable: false,
        retryAfterSeconds: null,
      } satisfies Partial<AskMessage>;
      const userMsg: AskMessage = {
        ...base,
        id: nextId(),
        role: "user",
        text: question,
        status: "done",
      };
      const answerId = nextId();
      const answer: AskMessage = {
        ...base,
        id: answerId,
        role: "assistant",
        text: "",
        status: "streaming",
      };
      setMessages([...previous, userMsg, answer]);

      const controller = new AbortController();
      controllerRef.current = controller;
      setBusy(true);
      const signal = AbortSignal.any([
        controller.signal,
        AbortSignal.timeout(CLIENT_TIMEOUT_MS),
      ]);
      let finished = false;
      const fail = (
        errorCode: string,
        retryable: boolean,
        retryAfterSeconds: number | null = null,
      ) => {
        finished = true;
        patchAnswer(answerId, (m) => ({
          ...m,
          status: "error",
          searching: false,
          errorCode,
          retryable,
          retryAfterSeconds,
        }));
      };

      try {
        const res = await fetch(PLAYBOOK_ASK_URL, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "text/event-stream",
          },
          body: JSON.stringify(body),
          signal,
          cache: "no-store",
        });
        if (!res.ok || !res.body) {
          const envelope = (await res.json().catch(() => null)) as {
            error?: { code?: string; details?: unknown };
          } | null;
          const code =
            envelope?.error?.code ??
            (res.status === 429 ? "ASK_RATE_LIMITED" : "ASK_UNAVAILABLE");
          fail(
            code,
            res.status >= 500 || res.status === 429,
            retryAfterFrom(envelope?.error?.details),
          );
          return;
        }

        const reader = res.body
          .pipeThrough(new TextDecoderStream())
          .getReader();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          const blocks = buffer.split(/\r?\n\r?\n/);
          buffer = blocks.pop() ?? "";
          for (const block of blocks) {
            const event = parseEvent(block);
            if (!event) continue;
            const d = event.data;
            switch (event.type) {
              case "ask.started":
                patchAnswer(answerId, (m) => ({
                  ...m,
                  mode: d.mode ?? m.mode,
                }));
                break;
              case "ask.delta":
                if (d.text)
                  patchAnswer(answerId, (m) => ({
                    ...m,
                    text: m.text + d.text,
                    searching: false,
                  }));
                break;
              case "ask.citation":
                patchAnswer(answerId, (m) => {
                  const known = new Set(m.citations.map((c) => c.marker));
                  return {
                    ...m,
                    citations: [
                      ...m.citations,
                      ...d.citations.filter((c) => !known.has(c.marker)),
                    ],
                  };
                });
                break;
              case "ask.tool":
                patchAnswer(answerId, (m) => ({
                  ...m,
                  searching:
                    d.tool === "knowledge_base_retrieve" &&
                    d.toolStatus === "started",
                  toolRefused: m.toolRefused || d.toolStatus === "refused",
                }));
                break;
              case "ask.notice":
                if (d.noticeCode) {
                  const code = d.noticeCode;
                  patchAnswer(answerId, (m) => ({
                    ...m,
                    notices: m.notices.includes(code)
                      ? m.notices
                      : [...m.notices, code],
                    mode: code === "direct_mode" ? "direct" : m.mode,
                  }));
                }
                break;
              case "ask.completed":
                finished = true;
                patchAnswer(answerId, (m) => ({
                  ...m,
                  status: "done",
                  searching: false,
                  mode: d.mode ?? m.mode,
                  uncited: d.uncited ?? m.citations.length === 0,
                }));
                break;
              case "ask.error":
                fail(d.errorCode ?? "ASK_UNAVAILABLE", d.retryable ?? false);
                break;
            }
          }
        }
        if (!finished) fail("ASK_UNAVAILABLE", true);
      } catch {
        if (finished) return;
        if (controller.signal.aborted) {
          finished = true;
          patchAnswer(answerId, (m) => ({
            ...m,
            status: "stopped",
            searching: false,
          }));
        } else {
          fail(signal.aborted ? "ASK_TIMEOUT" : "ASK_UNAVAILABLE", true);
        }
      } finally {
        if (controllerRef.current === controller) controllerRef.current = null;
        setBusy(false);
      }
    },
    [locale, patchAnswer],
  );

  const stop = useCallback(() => controllerRef.current?.abort(), []);

  const clear = useCallback(() => {
    controllerRef.current?.abort();
    setMessages([]);
  }, []);

  return { messages, busy, ask, stop, clear };
}

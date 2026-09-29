import { getCurrentUser } from "@/lib/actions/auth/auth.service";
import { internalFetch } from "@/lib/api-client";

import type { ChatRequest, ChatResponse } from "./playground.types";

/**
 * Playground service — runs a one-shot completion against the real streaming
 * chat backend (`POST /api/v1/chat`). The selected agent is forwarded, an
 * optional system prompt is prepended as a leading `system` message, and the
 * SSE stream is consumed server-side and aggregated into a single response.
 * Token/cost usage is not surfaced by the stream to this consumer, so it is
 * reported as 0.
 */

export async function sendChatMessage(
  request: ChatRequest,
): Promise<ChatResponse> {
  const user = await getCurrentUser();
  if (!user) throw new Error("Not authenticated");

  const systemPrompt = request.systemPrompt?.trim();
  const messages = systemPrompt
    ? [{ role: "system" as const, content: systemPrompt }, ...request.messages]
    : request.messages;

  const started = Date.now();
  const res = await internalFetch("/api/v1/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-User-Id": user.id,
      "X-User-Email": user.email ?? "",
    },
    body: JSON.stringify({ messages, agent: request.agent }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Playground chat failed: ${res.status}`);
  }

  const content = await collectSseText(res.body);
  const latencyMs = Date.now() - started;

  return {
    message: {
      id: crypto.randomUUID(),
      role: "assistant",
      content: content || "(no response)",
      timestamp: new Date().toISOString(),
      latencyMs,
    },
    usage: { inputTokens: 0, outputTokens: 0, cost: 0 },
  };
}

/** Aggregate `text-delta` events from the assistant-stream SSE body. */
async function collectSseText(
  body: ReadableStream<Uint8Array>,
): Promise<string> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let out = "";

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith("data:")) continue;
      const payload = line.slice(5).trim();
      if (!payload || payload === "[DONE]") continue;
      try {
        const evt = JSON.parse(payload) as {
          type?: string;
          textDelta?: string;
        };
        if (evt.type === "text-delta" && evt.textDelta) out += evt.textDelta;
      } catch {
        // Non-JSON keepalive / comment line — ignore.
      }
    }
  }
  return out.trim();
}

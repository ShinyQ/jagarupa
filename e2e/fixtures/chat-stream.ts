/**
 * A canned assistant-stream SSE response, matching the wire format emitted by
 * `services/api/app/domains/chat/chat_service.py` (`_sse` -> `data: {json}\n\n`).
 *
 * Replaying this instead of calling a real model keeps the suite deterministic
 * and credential-free, while still driving the full `useDataStreamRuntime`
 * parsing path -- which is the part the assistant-ui upgrade puts at risk.
 *
 * The content deliberately includes a fenced code block, inline math, and a
 * mermaid block so that one spec covers shiki, katex, and mermaid rendering.
 */
const CHUNKS = [
  { type: "step-start" },
  { type: "text-delta", textDelta: "Here is a code block:\n\n" },
  { type: "text-delta", textDelta: "```python\ndef add(a, b):\n" },
  { type: "text-delta", textDelta: "    return a + b\n```\n\n" },
  { type: "text-delta", textDelta: "And some math: $E = mc^2$\n\n" },
  { type: "text-delta", textDelta: "```mermaid\ngraph TD;\n  A-->B;\n```\n" },
  { type: "step-finish", finishReason: "stop", isContinued: false },
];

export const CHAT_STREAM_BODY =
  CHUNKS.map((chunk) => `data: ${JSON.stringify(chunk)}\n\n`).join("") +
  // The backend terminates the stream with a literal [DONE] sentinel.
  "data: [DONE]\n\n";

export const CHAT_STREAM_HEADERS = {
  "content-type": "text/event-stream; charset=utf-8",
  "cache-control": "no-cache",
  connection: "keep-alive",
};

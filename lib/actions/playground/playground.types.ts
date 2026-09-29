export type MessageRole = "user" | "assistant" | "system";

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
  tokens?: number;
  latencyMs?: number;
};

export type ChatRequest = {
  /** Name of the agent to run (from GET /api/v1/agents). */
  agent?: string;
  messages: Array<{ role: MessageRole; content: string }>;
  /** Optional steering prompt, prepended as a leading `system` message. */
  systemPrompt?: string;
};

export type ChatResponse = {
  message: ChatMessage;
  usage: { inputTokens: number; outputTokens: number; cost: number };
};

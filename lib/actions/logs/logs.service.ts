import { internalJson } from "@/lib/api-client";

import type { ConversationLog, LogsFilter } from "./logs.types";

/**
 * Logs service — conversation logs from the FastAPI backend, derived from the
 * real `chat_usage` telemetry (transcript, model, tokens, latency, status).
 */

export async function searchLogs(
  filter: LogsFilter,
): Promise<{ logs: ConversationLog[]; total: number }> {
  const params = new URLSearchParams();
  if (filter.query) params.set("query", filter.query);
  if (filter.status) params.set("status", filter.status);
  if (filter.page) params.set("page", String(filter.page));
  if (filter.pageSize) params.set("pageSize", String(filter.pageSize));
  const qs = params.toString();

  const { res, json } = await internalJson<{
    logs: ConversationLog[];
    total: number;
  }>(`/api/v1/logs${qs ? `?${qs}` : ""}`);
  if (!res.ok) throw new Error(`Log search failed: ${res.status}`);
  return json;
}

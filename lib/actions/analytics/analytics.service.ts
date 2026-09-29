import { internalJson } from "@/lib/api-client";

import type {
  AnalyticsOverview,
  ModelUsage,
  TimeRange,
} from "./analytics.types";

/**
 * Analytics service — aggregates real chat-usage telemetry from the FastAPI
 * backend (Cosmos `chat_usage` container). Call volume, latency, and error rate
 * are real; cost is estimated from tokens via the backend's configured rate.
 */

export async function getOverview(
  range: TimeRange,
): Promise<AnalyticsOverview> {
  const { res, json } = await internalJson<AnalyticsOverview>(
    `/api/v1/analytics/overview?range=${encodeURIComponent(range)}`,
  );
  if (!res.ok) throw new Error(`Analytics overview failed: ${res.status}`);
  return json;
}

export async function getModelUsage(range: TimeRange): Promise<ModelUsage[]> {
  const { res, json } = await internalJson<ModelUsage[]>(
    `/api/v1/analytics/models?range=${encodeURIComponent(range)}`,
  );
  if (!res.ok) throw new Error(`Model usage failed: ${res.status}`);
  return json;
}

import { internalJson } from "@/lib/api-client";

import type { Model } from "./models.types";

/**
 * Models service — the AI models observed in real usage plus the configured
 * default, aggregated by the FastAPI backend from the `chat_usage` telemetry.
 */

export async function listModels(): Promise<Model[]> {
  const { res, json } = await internalJson<Model[]>("/api/v1/models");
  if (!res.ok) throw new Error(`List models failed: ${res.status}`);
  return json;
}

export async function getModel(id: string): Promise<Model | null> {
  // The backend has no single-model endpoint; select from the aggregated list.
  const models = await listModels();
  return models.find((m) => m.id === id) ?? null;
}

/**
 * Client-side types and fetch helpers for the agent management feature.
 * These hit the BFF routes under `/api/v1/admin/agents`, which proxy to FastAPI.
 */

export type AgentDefinition = {
  id: string;
  name: string;
  displayName: string | null;
  description: string | null;
  instructions: string;
  tools: string[];
  provider: string | null;
  model: string | null;
  createdAt: string | null;
  updatedAt: string | null;
};

export type AvailableTool = {
  name: string;
  description: string;
};

/** Payload for creating/updating an agent. `name` is omitted on update. */
export type AgentInput = {
  name?: string;
  displayName: string;
  description: string;
  instructions: string;
  tools: string[];
  provider?: string | null;
  model?: string | null;
};

const BASE = "/api/v1/admin/agents";

async function parseError(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as {
      detail?: string;
      error?: { message?: string };
    };
    return (
      body.detail ?? body.error?.message ?? `Request failed (${res.status})`
    );
  } catch {
    return `Request failed (${res.status})`;
  }
}

export async function fetchAgents(): Promise<AgentDefinition[]> {
  const res = await fetch(BASE, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AgentDefinition[];
}

export async function fetchAgent(name: string): Promise<AgentDefinition> {
  const res = await fetch(`${BASE}/${encodeURIComponent(name)}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AgentDefinition;
}

export async function fetchAvailableTools(): Promise<AvailableTool[]> {
  const res = await fetch(`${BASE}/available-tools`, { cache: "no-store" });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AvailableTool[];
}

export async function createAgent(input: AgentInput): Promise<AgentDefinition> {
  const res = await fetch(BASE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AgentDefinition;
}

export async function updateAgent(
  name: string,
  input: AgentInput,
): Promise<AgentDefinition> {
  const res = await fetch(`${BASE}/${encodeURIComponent(name)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AgentDefinition;
}

export async function deleteAgent(name: string): Promise<void> {
  const res = await fetch(`${BASE}/${encodeURIComponent(name)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseError(res));
}

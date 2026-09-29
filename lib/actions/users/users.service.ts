import { internalJson } from "@/lib/api-client";

import type { UserRecord, UsersFilter } from "./users.types";

/**
 * Users service — the distinct users who have actually used the assistant,
 * derived by the FastAPI backend from real `chat_usage` activity. Role/status
 * use pragmatic defaults until a real identity store is wired (auth is stubbed).
 */

export async function searchUsers(
  filter: UsersFilter,
): Promise<{ users: UserRecord[]; total: number }> {
  const params = new URLSearchParams();
  if (filter.query) params.set("query", filter.query);
  if (filter.role) params.set("role", filter.role);
  if (filter.page) params.set("page", String(filter.page));
  if (filter.pageSize) params.set("pageSize", String(filter.pageSize));
  const qs = params.toString();

  const { res, json } = await internalJson<{
    users: UserRecord[];
    total: number;
  }>(`/api/v1/users${qs ? `?${qs}` : ""}`);
  if (!res.ok) throw new Error(`User search failed: ${res.status}`);
  return json;
}

export async function getUser(id: string): Promise<UserRecord | null> {
  // No single-user endpoint; select from the (small) aggregated list.
  const { users } = await searchUsers({ pageSize: 1000 });
  return users.find((u) => u.id === id) ?? null;
}

import "server-only";

import { internalApiUrl } from "@/lib/config/backend";
import { assertDemoCanWrite } from "@/lib/demo/demo";

export type InternalFetchInit = RequestInit & {
  /** Propagated as `X-Request-Id` to FastAPI (baseline §8). */
  requestId?: string;
};

/**
 * Server-only fetch to the internal FastAPI host. Never import from client components.
 */
export async function internalFetch(
  path: string,
  init: InternalFetchInit = {},
): Promise<Response> {
  if (/^https?:\/\//i.test(path) || path.startsWith("//")) {
    throw new Error("Absolute URLs are not allowed in internalFetch");
  }

  const { requestId: incomingId, ...rest } = init;
  const requestId = incomingId ?? crypto.randomUUID();
  const headers = new Headers(rest.headers);
  headers.set("X-Request-Id", requestId);
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  // Every backend call in this app funnels through here, so this one check covers
  // all mutations — including server actions, which bypass middleware entirely.
  await assertDemoCanWrite(
    (rest.method ?? "GET").toString(),
    normalizedPath.split("?")[0],
  );
  const url = internalApiUrl(normalizedPath);
  return fetch(url, {
    ...rest,
    headers,
    cache: "no-store",
  });
}

export async function internalJson<T>(
  path: string,
  init: InternalFetchInit = {},
): Promise<{ res: Response; json: T; requestId: string }> {
  const requestId = init.requestId ?? crypto.randomUUID();
  const res = await internalFetch(path, { ...init, requestId });
  const json = (await res.json()) as T;
  return { res, json, requestId };
}

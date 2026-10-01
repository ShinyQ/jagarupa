import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import {
  internalFetchStudy,
  toApiError,
} from "@/lib/api-client/internal-fetch";
import { STUDY_TOKEN_PATTERN } from "@/lib/types/eval";

const TIMEOUT_MS = 10_000;

/**
 * Rater api call: no session, authorized only by the invite token sent as
 * `X-JR-Study-Token` (FR-053). Malformed tokens never reach the api and get
 * the same neutral answer as unknown ones.
 */
export async function studyJson<T>(
  path: string,
  token: string,
  init: RequestInit = {},
): Promise<T> {
  if (!STUDY_TOKEN_PATTERN.test(token)) throw new ActionError("STUDY_LINK_INVALID");
  const res = await internalFetchStudy(
    path,
    { ...init, signal: init.signal ?? AbortSignal.timeout(TIMEOUT_MS) },
    token,
  );
  if (res.status === 404) {
    await res.body?.cancel();
    throw new ActionError("STUDY_LINK_INVALID");
  }
  if (!res.ok) throw await toApiError(res);
  return (await res.json()) as T;
}

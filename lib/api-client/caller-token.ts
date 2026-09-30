import "server-only";

import { type AccessToken, DefaultAzureCredential } from "@azure/identity";

/** Refresh the cached token this long before it expires. */
const REFRESH_MARGIN_MS = 5 * 60 * 1000;

const state = globalThis as typeof globalThis & {
  __jrCredential?: DefaultAzureCredential;
  __jrToken?: AccessToken;
  __jrTokenPending?: Promise<AccessToken | null>;
  __jrAudienceWarned?: boolean;
  __jrTokenErrorLogged?: boolean;
};

function audienceScope(): string | null {
  const audience = process.env.API_AUDIENCE?.trim().replace(/\/+$/, "");
  if (!audience) return null;
  return audience.endsWith("/.default") ? audience : `${audience}/.default`;
}

/**
 * Entra access token of the web caller identity for the api audience
 * (research R1). Cached until shortly before expiry. Returns null when
 * `API_AUDIENCE` is unset or acquisition fails, so the api answers 401
 * instead of the web tier crashing.
 */
export async function getCallerToken(): Promise<string | null> {
  const scope = audienceScope();
  if (!scope) {
    if (!state.__jrAudienceWarned) {
      state.__jrAudienceWarned = true;
      console.warn(
        "API_AUDIENCE is not set; api calls are sent without a caller token.",
      );
    }
    return null;
  }

  const cached = state.__jrToken;
  if (cached && cached.expiresOnTimestamp - Date.now() > REFRESH_MARGIN_MS) {
    return cached.token;
  }

  if (!state.__jrTokenPending) {
    state.__jrCredential ??= new DefaultAzureCredential();
    state.__jrTokenPending = state.__jrCredential
      .getToken(scope)
      .then((token) => {
        state.__jrToken = token ?? undefined;
        state.__jrTokenErrorLogged = false;
        return token;
      })
      .catch((error: unknown) => {
        if (!state.__jrTokenErrorLogged) {
          state.__jrTokenErrorLogged = true;
          console.error("Failed to acquire the api caller token", error);
        }
        return null;
      })
      .finally(() => {
        state.__jrTokenPending = undefined;
      });
  }
  const token = await state.__jrTokenPending;
  return token?.token ?? null;
}

import { cookies } from "next/headers";

import { writeSession } from "@/lib/actions/auth/auth.repository";
import { resolveIdentity } from "@/lib/actions/tenancy/tenancy.service";
import {
  decodeIdTokenClaims,
  EntraClaimError,
  entraUserId,
  exchangeCodeForTokens,
  getEntraConfig,
  isEntraConfigured,
} from "@/lib/auth/entra";
import { isPlatformOpsAllowlisted, OPS_HOME_HREF } from "@/lib/auth/ops";
import { isPlatformOperator } from "@/lib/auth/platform-ops";
import { loginErrorRedirect, seeOther } from "@/lib/auth/redirects";

const STATE_COOKIE = "entra_oauth_state";
const NONCE_COOKIE = "entra_oauth_nonce";

export const runtime = "nodejs";

/**
 * Entra ID callback (FR-005, FR-011a): exchange the code, read the verified
 * email, resolve (and on first sign-in provision) the tenant via the api,
 * write `jr_session`, then open the seller home or the no-access page.
 */
export async function GET(request: Request) {
  const requestUrl = new URL(request.url);
  const code = requestUrl.searchParams.get("code");
  const stateParam = requestUrl.searchParams.get("state");
  const oauthError = requestUrl.searchParams.get("error");

  if (!isEntraConfigured()) {
    return loginErrorRedirect(request, "entra_unavailable");
  }
  if (oauthError) {
    return loginErrorRedirect(
      request,
      oauthError === "access_denied" ? "access_denied" : "generic",
    );
  }
  if (!code || !stateParam) {
    return loginErrorRedirect(request, "missing_code");
  }

  const store = await cookies();
  const expectedState = store.get(STATE_COOKIE)?.value;
  const expectedNonce = store.get(NONCE_COOKIE)?.value;
  store.delete(STATE_COOKIE);
  store.delete(NONCE_COOKIE);
  if (!expectedState || expectedState !== stateParam) {
    return loginErrorRedirect(request, "invalid_state");
  }

  try {
    const config = getEntraConfig();
    const tokens = await exchangeCodeForTokens(config, code);
    const claims = decodeIdTokenClaims(tokens.id_token, {
      clientId: config.clientId,
      nonce: expectedNonce,
    });

    const resolved = await resolveIdentity(
      entraUserId(claims.issuer, claims.subject),
      {
        provider: "entra",
        issuer: claims.issuer,
        subject: claims.subject,
        email: claims.email,
        emailVerified: true,
        displayName: claims.name,
      },
    );

    const platformOps = isPlatformOpsAllowlisted(resolved.userId);
    const platformOps = isPlatformOperator({
      objectId: claims.objectId,
      userId: resolved.userId,
    });
    const platformOps = isPlatformOperator({ userId: resolved.userId });

    await writeSession({
      userId: resolved.userId,
      provider: "entra",
      email: claims.email,
      name: claims.name,
      activeTenantId: resolved.activeTenantId,
      platformOps,
    });

    return seeOther(
      request,
      resolved.activeTenantId
        ? "/app"
        : platformOps
          ? OPS_HOME_HREF
          : "/no-access",
    );
    if (resolved.activeTenantId) return seeOther(request, "/app");
    return seeOther(request, platformOps ? "/ops/health" : "/no-access");
  } catch (error) {
    if (error instanceof EntraClaimError) {
      return loginErrorRedirect(
        request,
        error.reason === "unverified_email"
          ? "unverified_email"
          : "token_exchange_failed",
      );
    }
    console.error("Entra callback failed", error);
    return loginErrorRedirect(request, "token_exchange_failed");
  }
}

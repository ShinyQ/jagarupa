import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { writeEntraSession } from "@/lib/actions/auth/auth.repository";
import {
  decodeIdTokenClaims,
  exchangeCodeForTokens,
  getEntraConfig,
} from "@/lib/auth/entra";

const STATE_COOKIE = "entra_oauth_state";
const NONCE_COOKIE = "entra_oauth_nonce";

export const runtime = "nodejs";

function getBaseUrl(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-host");
  const proto = request.headers.get("x-forwarded-proto") ?? "https";
  if (forwarded) return `${proto}://${forwarded}`;
  const host = request.headers.get("host");
  if (host) return `${proto}://${host}`;
  return process.env.APP_URL ?? "http://localhost:3000";
}

function loginErrorRedirect(request: Request, reason: string): NextResponse {
  const url = new URL("/login", getBaseUrl(request));
  url.searchParams.set("error", reason);
  return NextResponse.redirect(url);
}

export async function GET(request: Request) {
  const requestUrl = new URL(request.url);
  const code = requestUrl.searchParams.get("code");
  const stateParam = requestUrl.searchParams.get("state");
  const oauthError = requestUrl.searchParams.get("error");

  if (oauthError) {
    return loginErrorRedirect(request, oauthError);
  }
  if (!code || !stateParam) {
    return loginErrorRedirect(request, "missing_code");
  }

  const store = await cookies();
  const expectedState = store.get(STATE_COOKIE)?.value;
  store.delete(STATE_COOKIE);
  store.delete(NONCE_COOKIE);
  if (!expectedState || expectedState !== stateParam) {
    return loginErrorRedirect(request, "invalid_state");
  }

  try {
    const config = getEntraConfig();
    const tokens = await exchangeCodeForTokens(config, code);
    const claims = decodeIdTokenClaims(tokens.id_token);

    await writeEntraSession(claims.sub, claims.email, claims.name);

    return NextResponse.redirect(new URL("/home", getBaseUrl(request)));
  } catch (error) {
    console.error("Entra callback failed", error);
    return loginErrorRedirect(request, "token_exchange_failed");
  }
}

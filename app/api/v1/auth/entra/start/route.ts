import { randomBytes } from "node:crypto";

import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { buildAuthorizeUrl, getEntraConfig, isEntraConfigured } from "@/lib/auth/entra";
import { loginErrorRedirect } from "@/lib/auth/redirects";

const STATE_COOKIE = "entra_oauth_state";
const NONCE_COOKIE = "entra_oauth_nonce";
const FIVE_MINUTES = 60 * 5;

export const runtime = "nodejs";

export async function GET(request: Request) {
  if (!isEntraConfigured()) {
    return loginErrorRedirect(request, "entra_unavailable");
  }
  const config = getEntraConfig();
  const state = randomBytes(32).toString("base64url");
  const nonce = randomBytes(32).toString("base64url");

  const cookieOpts = {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: FIVE_MINUTES,
  };
  const store = await cookies();
  store.set(STATE_COOKIE, state, cookieOpts);
  store.set(NONCE_COOKIE, nonce, cookieOpts);
  return NextResponse.redirect(buildAuthorizeUrl(config, state, nonce));
}

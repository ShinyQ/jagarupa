import { randomBytes } from "node:crypto";

import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { buildAuthorizeUrl, getEntraConfig } from "@/lib/auth/entra";

const STATE_COOKIE = "entra_oauth_state";
const NONCE_COOKIE = "entra_oauth_nonce";
const FIVE_MINUTES = 60 * 5;

export const runtime = "nodejs";

export async function GET() {
  let config;
  try {
    config = getEntraConfig();
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Entra config error";
    return NextResponse.json(
      { error: { code: "CONFIG_ERROR", message } },
      { status: 500 },
    );
  }

  const state = randomBytes(32).toString("base64url");
  const nonce = randomBytes(32).toString("base64url");
  const authorizeUrl = buildAuthorizeUrl(config, state, nonce);

  const response = NextResponse.redirect(authorizeUrl);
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
  return response;
}

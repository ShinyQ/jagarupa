import { createHash, createHmac, timingSafeEqual } from "node:crypto";

import { cookies } from "next/headers";

import "server-only";

import {
  DEMO_EMAIL,
  DEMO_NAME,
  DEMO_USER_ID,
  isDemoLoginEnabled,
} from "@/lib/demo/demo.config";

import type { SessionUser } from "./auth.types";
import { EMAIL_PATTERN, normalizeEmail } from "./auth.validation";

export const SESSION_COOKIE = "template_session";
const SESSION_TTL_SECONDS = 60 * 60 * 24 * 7;
const MS_PER_SECOND = 1000;
const globalWithSecret = globalThis as typeof globalThis & {
  __devSessionSecret?: string;
};

type SessionPayload = {
  sub: string;
  email: string;
  name?: string;
  iat: number;
  exp: number;
  roles: Array<{ groupId: string; role: string }>;
  /** Marks a session minted by the Demo Login button. Enforced as read-only. */
  demo?: boolean;
};

function getSessionSecret(): string {
  const configured = process.env.AUTH_SESSION_SECRET?.trim();
  if (configured) return configured;
  if (process.env.NODE_ENV === "production") {
    throw new Error("Missing AUTH_SESSION_SECRET in production");
  }
  if (!globalWithSecret.__devSessionSecret) {
    globalWithSecret.__devSessionSecret = createHash("sha256")
      .update(`ai-me-template-dev:${process.cwd()}`)
      .digest("hex");
    console.warn(
      "AUTH_SESSION_SECRET is not set in development; configure it for stable sessions.",
    );
  }
  return globalWithSecret.__devSessionSecret;
}

function sign(payload: string): string {
  return createHmac("sha256", getSessionSecret())
    .update(payload)
    .digest("base64url");
}

function encodeSession(payload: SessionPayload): string {
  const encodedPayload = Buffer.from(JSON.stringify(payload), "utf8").toString(
    "base64url",
  );
  const signature = sign(encodedPayload);
  return `${encodedPayload}.${signature}`;
}

function decodeSession(token: string): SessionPayload | null {
  const [encodedPayload, signature] = token.split(".");
  if (!encodedPayload || !signature) return null;

  const expected = sign(encodedPayload);
  const providedBuf = Buffer.from(signature);
  const expectedBuf = Buffer.from(expected);
  if (
    providedBuf.length !== expectedBuf.length ||
    !timingSafeEqual(providedBuf, expectedBuf)
  ) {
    return null;
  }

  try {
    const parsed = JSON.parse(
      Buffer.from(encodedPayload, "base64url").toString("utf8"),
    ) as Partial<SessionPayload>;

    if (
      typeof parsed?.sub !== "string" ||
      typeof parsed?.email !== "string" ||
      !EMAIL_PATTERN.test(parsed.email) ||
      typeof parsed?.iat !== "number" ||
      typeof parsed?.exp !== "number" ||
      !Array.isArray(parsed?.roles)
    ) {
      return null;
    }
    if (parsed.exp < Math.floor(Date.now() / MS_PER_SECOND)) return null;
    // Turning the flag off must invalidate demo cookies already in the wild,
    // otherwise a demo visitor keeps an elevated session after it is revoked.
    if (parsed.demo === true && !isDemoLoginEnabled()) return null;
    return parsed as SessionPayload;
  } catch {
    return null;
  }
}

/**
 * Read the session from the cookie store.
 *
 * Replace the hardcoded user below with your auth provider's JWT decode,
 * NextAuth session read, or database lookup.
 */
export async function readSession(): Promise<SessionUser | null> {
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value;
  if (!token) return null;
  const session = decodeSession(token);
  if (!session) return null;

  return {
    id: session.sub,
    email: session.email,
    name: session.name ?? session.email,
    roles: session.roles,
    demo: session.demo === true,
  };
}

/**
 * Write a session cookie.
 */
export async function writeSession(value: string): Promise<void> {
  const email = normalizeEmail(value);
  const now = Math.floor(Date.now() / MS_PER_SECOND);
  const token = encodeSession({
    sub: `user:${email}`,
    email,
    iat: now,
    exp: now + SESSION_TTL_SECONDS,
    roles: [{ groupId: "default", role: "user" }],
  });

  const store = await cookies();
  store.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: SESSION_TTL_SECONDS,
  });
}

/**
 * Clear the session cookie.
 */
export async function clearSession(): Promise<void> {
  const store = await cookies();
  store.delete(SESSION_COOKIE);
}

/**
 * Write an Entra ID (Microsoft) session.
 */
export async function writeEntraSession(
  entraOid: string,
  email: string,
  name: string,
): Promise<void> {
  const normalizedEmail = normalizeEmail(email);
  const now = Math.floor(Date.now() / MS_PER_SECOND);
  const token = encodeSession({
    sub: `entra:${entraOid}`,
    email: normalizedEmail,
    name,
    iat: now,
    exp: now + SESSION_TTL_SECONDS,
    roles: [{ groupId: "default", role: "admin" }],
  });

  const store = await cookies();
  store.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: SESSION_TTL_SECONDS,
  });
}

/**
 * Write a demo session. Carries the admin role so the demo user can reach every
 * page, and `demo: true` so every write is rejected downstream in `internalFetch`.
 */
export async function writeDemoSession(): Promise<void> {
  const now = Math.floor(Date.now() / MS_PER_SECOND);
  const token = encodeSession({
    sub: DEMO_USER_ID,
    email: DEMO_EMAIL,
    name: DEMO_NAME,
    iat: now,
    exp: now + SESSION_TTL_SECONDS,
    roles: [{ groupId: "default", role: "admin" }],
    demo: true,
  });

  const store = await cookies();
  store.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: SESSION_TTL_SECONDS,
  });
}

import { createHash, createHmac, timingSafeEqual } from "node:crypto";

import { cookies } from "next/headers";

import "server-only";

import { isPasswordLoginEnabled } from "@/lib/auth/password";
import { isDemoLoginEnabled } from "@/lib/demo/demo.config";
import type {
  SessionPayload,
  SessionProvider,
  SessionUser,
} from "@/lib/types/session";

export const SESSION_COOKIE = "jr_session";
const SESSION_TTL_SECONDS = 60 * 60 * 24 * 7;
const DEMO_SESSION_TTL_SECONDS = 60 * 60 * 12;
const MS_PER_SECOND = 1000;
const globalWithSecret = globalThis as typeof globalThis & {
  __devSessionSecret?: string;
};

function getSessionSecret(): string {
  const configured = process.env.AUTH_SESSION_SECRET?.trim();
  if (configured) return configured;
  if (process.env.NODE_ENV === "production") {
    throw new Error("Missing AUTH_SESSION_SECRET in production");
  }
  if (!globalWithSecret.__devSessionSecret) {
    globalWithSecret.__devSessionSecret = createHash("sha256")
      .update(`jagarupa-dev:${process.cwd()}`)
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
  return `${encodedPayload}.${sign(encodedPayload)}`;
}

function isProvider(value: unknown): value is SessionProvider {
  return value === "entra" || value === "password" || value === "demo";
}

/** Providers whose sessions may carry the operator flag (never demo). */
function mayCarryOps(provider: SessionProvider): boolean {
  return provider === "entra" || provider === "password";
}

function decodeSession(token: string): SessionPayload | null {
  const [encodedPayload, signature] = token.split(".");
  if (!encodedPayload || !signature) return null;

  const providedBuf = Buffer.from(signature);
  const expectedBuf = Buffer.from(sign(encodedPayload));
  if (
    providedBuf.length !== expectedBuf.length ||
    !timingSafeEqual(providedBuf, expectedBuf)
  ) {
    return null;
  }

  try {
    const p = JSON.parse(
      Buffer.from(encodedPayload, "base64url").toString("utf8"),
    ) as Partial<SessionPayload>;
    if (
      p?.v !== 1 ||
      typeof p.userId !== "string" ||
      !isProvider(p.provider) ||
      typeof p.email !== "string" ||
      typeof p.name !== "string" ||
      !(p.activeTenantId === null || typeof p.activeTenantId === "string") ||
      typeof p.demo !== "boolean" ||
      !(p.platformOps === undefined || typeof p.platformOps === "boolean") ||
      typeof p.iat !== "number" ||
      typeof p.exp !== "number"
    ) {
      return null;
    }
    if (p.exp < Math.floor(Date.now() / MS_PER_SECOND)) return null;
    // Turning the flag off must invalidate demo cookies already issued.
    if (p.demo && !isDemoLoginEnabled()) return null;
    // A demo session can never carry the operator flag.
    if (p.demo && p.platformOps) return null;
    // Only the demo provider may be a demo session, and the reverse.
    if (p.demo !== (p.provider === "demo")) return null;
    // Turning password login off must invalidate password cookies already issued.
    if (p.provider === "password" && !isPasswordLoginEnabled()) return null;
    return p as SessionPayload;
  } catch {
    return null;
  }
}

/** Read and verify the `jr_session` cookie. */
export async function readSession(): Promise<SessionUser | null> {
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value;
  if (!token) return null;
  const session = decodeSession(token);
  if (!session) return null;
  return {
    userId: session.userId,
    provider: session.provider,
    email: session.email,
    name: session.name,
    activeTenantId: session.activeTenantId,
    demo: session.demo,
    platformOps:
      mayCarryOps(session.provider) &&
      !session.demo &&
      session.platformOps === true,
  };
}

export type WriteSessionInput = {
  userId: string;
  provider: SessionProvider;
  email: string;
  name: string;
  activeTenantId: string | null;
  /** Platform operator flag (016, 013 allowlist); ignored unless the provider is `entra` or `password`. */
  platformOps?: boolean;
};

/** Write the signed session cookie. Demo sessions live 12 hours, others 7 days. */
export async function writeSession(input: WriteSessionInput): Promise<void> {
  const demo = input.provider === "demo";
  const ttl = demo ? DEMO_SESSION_TTL_SECONDS : SESSION_TTL_SECONDS;
  const now = Math.floor(Date.now() / MS_PER_SECOND);
  const token = encodeSession({
    v: 1,
    userId: input.userId,
    provider: input.provider,
    email: input.email.trim().toLowerCase(),
    name: input.name,
    activeTenantId: input.activeTenantId,
    demo,
    ...(mayCarryOps(input.provider) && input.platformOps === true
      ? { platformOps: true }
      : {}),
    iat: now,
    exp: now + ttl,
  });

  const store = await cookies();
  store.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge: ttl,
  });
}

/** Clear the session cookie. */
export async function clearSession(): Promise<void> {
  const store = await cookies();
  store.delete(SESSION_COOKIE);
}

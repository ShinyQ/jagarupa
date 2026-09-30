import { createHash } from "node:crypto";

import { ManagedIdentityCredential } from "@azure/identity";
import "server-only";

export type EntraConfig = {
  /** Authority tenant segment; `organizations` unless the 002 app registration pins one. */
  tenantId: string;
  clientId: string;
  /** Developer-owned secret (localhost-only registrations). */
  clientSecret?: string;
  /** Client id of the managed identity whose token is the federated client assertion. */
  assertionIdentityClientId?: string;
  redirectUri: string;
  scopes: string[];
};

export type EntraClaims = {
  issuer: string;
  subject: string;
  email: string;
  name: string;
  /** Entra object id (`oid`), used only for the platform ops allowlist (013). */
  objectId: string | null;
};

export class EntraClaimError extends Error {
  constructor(readonly reason: "unverified_email" | "invalid_token") {
    super(reason);
    this.name = "EntraClaimError";
  }
}

/** True when the Microsoft sign-in option can be offered in this environment. */
export function isEntraConfigured(): boolean {
  return Boolean(
    process.env.ENTRA_CLIENT_ID &&
    process.env.ENTRA_REDIRECT_URI &&
    (process.env.ENTRA_ASSERTION_IDENTITY_CLIENT_ID?.trim() ||
      process.env.ENTRA_CLIENT_SECRET),
  );
}

export function getEntraConfig(): EntraConfig {
  const clientId = process.env.ENTRA_CLIENT_ID;
  const assertionIdentityClientId =
    process.env.ENTRA_ASSERTION_IDENTITY_CLIENT_ID?.trim() || undefined;
  const clientSecret = assertionIdentityClientId
    ? undefined
    : process.env.ENTRA_CLIENT_SECRET || undefined;
  const redirectUri = process.env.ENTRA_REDIRECT_URI;
  if (
    !clientId ||
    !redirectUri ||
    (!clientSecret && !assertionIdentityClientId)
  ) {
    throw new Error(
      "Entra ID is not configured. Set ENTRA_CLIENT_ID, ENTRA_REDIRECT_URI and either ENTRA_ASSERTION_IDENTITY_CLIENT_ID or ENTRA_CLIENT_SECRET.",
    );
  }
  return {
    tenantId: process.env.ENTRA_TENANT_ID?.trim() || "organizations",
    clientId,
    clientSecret,
    assertionIdentityClientId,
    redirectUri,
    scopes: ["openid", "profile", "email"],
  };
}

export function buildAuthorizeUrl(
  config: EntraConfig,
  state: string,
  nonce: string,
): string {
  const params = new URLSearchParams({
    client_id: config.clientId,
    response_type: "code",
    redirect_uri: config.redirectUri,
    response_mode: "query",
    scope: config.scopes.join(" "),
    state,
    nonce,
  });
  return `https://login.microsoftonline.com/${config.tenantId}/oauth2/v2.0/authorize?${params.toString()}`;
}

type TokenResponse = {
  access_token: string;
  id_token: string;
  token_type: string;
  expires_in: number;
};

const TOKEN_EXCHANGE_SCOPE = "api://AzureADTokenExchange/.default";
const JWT_BEARER_ASSERTION_TYPE =
  "urn:ietf:params:oauth:client-assertion-type:jwt-bearer";

let assertionCredential:
  { clientId: string; credential: ManagedIdentityCredential } | undefined;

/** Managed identity token used as the federated client assertion (no client secret). */
async function getClientAssertion(identityClientId: string): Promise<string> {
  if (assertionCredential?.clientId !== identityClientId) {
    assertionCredential = {
      clientId: identityClientId,
      credential: new ManagedIdentityCredential({ clientId: identityClientId }),
    };
  }
  const token =
    await assertionCredential.credential.getToken(TOKEN_EXCHANGE_SCOPE);
  if (!token?.token) {
    throw new Error("Managed identity returned no client assertion token");
  }
  return token.token;
}

async function clientAuthentication(
  config: EntraConfig,
): Promise<Record<string, string>> {
  if (config.assertionIdentityClientId) {
    return {
      client_assertion_type: JWT_BEARER_ASSERTION_TYPE,
      client_assertion: await getClientAssertion(
        config.assertionIdentityClientId,
      ),
    };
  }
  if (config.clientSecret) return { client_secret: config.clientSecret };
  throw new Error("Entra ID has no client credential configured");
}

export async function exchangeCodeForTokens(
  config: EntraConfig,
  code: string,
): Promise<TokenResponse> {
  const body = new URLSearchParams({
    client_id: config.clientId,
    ...(await clientAuthentication(config)),
    code,
    redirect_uri: config.redirectUri,
    grant_type: "authorization_code",
    scope: config.scopes.join(" "),
  });
  const res = await fetch(
    `https://login.microsoftonline.com/${config.tenantId}/oauth2/v2.0/token`,
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
      signal: AbortSignal.timeout(10_000),
    },
  );
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`Entra token exchange failed: ${res.status} ${detail}`);
  }
  return (await res.json()) as TokenResponse;
}

const ISSUER_PATTERN =
  /^https:\/\/login\.microsoftonline\.com\/[0-9a-f-]{36}\/v2\.0$/i;

/**
 * Read the id_token received directly from the token endpoint over TLS
 * (OIDC Core 3.1.3.7), checking issuer, audience, expiry and nonce.
 * The allowlist email is the UPN (`preferred_username`, always a verified
 * tenant domain) unless the tenant marks `email` as domain-verified (`xms_edov`).
 */
export function decodeIdTokenClaims(
  idToken: string,
  expected: { clientId: string; nonce: string | undefined },
): EntraClaims {
  const [, payload] = idToken.split(".");
  if (!payload) throw new EntraClaimError("invalid_token");
  const claims = JSON.parse(
    Buffer.from(payload, "base64url").toString("utf8"),
  ) as {
    iss?: string;
    aud?: string;
    exp?: number;
    nonce?: string;
    oid?: string;
    sub?: string;
    email?: string;
    preferred_username?: string;
    xms_edov?: boolean;
    name?: string;
  };

  if (
    !claims.iss ||
    !ISSUER_PATTERN.test(claims.iss) ||
    claims.aud !== expected.clientId ||
    typeof claims.exp !== "number" ||
    claims.exp * 1000 < Date.now() ||
    !expected.nonce ||
    claims.nonce !== expected.nonce
  ) {
    throw new EntraClaimError("invalid_token");
  }

  const subject = claims.sub ?? claims.oid;
  if (!subject) throw new EntraClaimError("invalid_token");

  const email =
    claims.xms_edov === true && claims.email
      ? claims.email
      : claims.preferred_username;
  if (!email || !email.includes("@")) {
    throw new EntraClaimError("unverified_email");
  }

  const normalized = email.trim().toLowerCase();
  return {
    issuer: claims.iss,
    subject,
    email: normalized,
    name: claims.name?.trim() || normalized,
    objectId: typeof claims.oid === "string" ? claims.oid : null,
  };
}

const BASE32_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567";

function base32(bytes: Uint8Array): string {
  let bits = 0;
  let value = 0;
  let out = "";
  for (const byte of bytes) {
    value = (value << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out += BASE32_ALPHABET[(value >>> (bits - 5)) & 31];
      bits -= 5;
    }
  }
  if (bits > 0) out += BASE32_ALPHABET[(value << (5 - bits)) & 31];
  return out;
}

/** `u-` + lowercase base32(sha256(iss + "|" + sub)), first 26 chars (research R3). */
export function entraUserId(issuer: string, subject: string): string {
  const digest = createHash("sha256").update(`${issuer}|${subject}`).digest();
  return `u-${base32(digest).slice(0, 26)}`;
}

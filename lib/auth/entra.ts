import "server-only";

export type EntraConfig = {
  tenantId: string;
  clientId: string;
  clientSecret: string;
  redirectUri: string;
  scopes: string[];
};

export type EntraClaims = {
  sub: string;
  email: string;
  name: string;
};

export function getEntraConfig(): EntraConfig {
  const tenantId = process.env.ENTRA_TENANT_ID;
  const clientId = process.env.ENTRA_CLIENT_ID;
  const clientSecret = process.env.ENTRA_CLIENT_SECRET;
  const redirectUri = process.env.ENTRA_REDIRECT_URI;
  if (!tenantId || !clientId || !clientSecret || !redirectUri) {
    throw new Error(
      "Entra ID is not configured. Set ENTRA_TENANT_ID, ENTRA_CLIENT_ID, ENTRA_CLIENT_SECRET, ENTRA_REDIRECT_URI in .env.local.",
    );
  }
  return {
    tenantId,
    clientId,
    clientSecret,
    redirectUri,
    scopes: ["openid", "profile", "email", "offline_access"],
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

export async function exchangeCodeForTokens(
  config: EntraConfig,
  code: string,
): Promise<TokenResponse> {
  const body = new URLSearchParams({
    client_id: config.clientId,
    client_secret: config.clientSecret,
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
    },
  );
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`Entra token exchange failed: ${res.status} ${detail}`);
  }
  return (await res.json()) as TokenResponse;
}

export function decodeIdTokenClaims(idToken: string): EntraClaims {
  const [, payload] = idToken.split(".");
  if (!payload) throw new Error("Malformed id_token");
  const json = Buffer.from(payload, "base64url").toString("utf8");
  const claims = JSON.parse(json) as {
    oid?: string;
    sub?: string;
    email?: string;
    preferred_username?: string;
    upn?: string;
    name?: string;
  };
  const email = claims.email ?? claims.preferred_username ?? claims.upn;
  const id = claims.oid ?? claims.sub;
  if (!email || !id) {
    throw new Error("id_token missing required claims (email, oid/sub)");
  }
  return { sub: id, email: email.toLowerCase(), name: claims.name ?? email };
}

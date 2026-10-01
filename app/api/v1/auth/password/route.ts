import { writeSession } from "@/lib/actions/auth/auth.repository";
import type {
  PasswordLoginRequest,
  PasswordLoginResponse,
} from "@/lib/actions/tenancy/tenancy.types";
import { internalFetch, toApiError } from "@/lib/api-client";
import { entraUserId } from "@/lib/auth/entra";
import { isPlatformOpsAllowlisted, OPS_HOME_HREF } from "@/lib/auth/ops";
import {
  EMAIL_MAX_LENGTH,
  isPasswordLoginEnabled,
  PASSWORD_MAX_LENGTH,
} from "@/lib/auth/password";
import { loginErrorRedirect, seeOther } from "@/lib/auth/redirects";
import { enforceSameOrigin } from "@/lib/auth/request-security";

export const runtime = "nodejs";

/** Same derivation as the api (`password_user_id`): issuer `password`, subject = lower-cased email. */
function passwordUserId(email: string): string {
  return entraUserId("password", email);
}

/**
 * Rate-limit key for the api. Container Apps appends the real peer to
 * `X-Forwarded-For`, so the last entry is the one a client cannot forge.
 */
function clientAddress(request: Request): string | null {
  const xff = request.headers.get("x-forwarded-for");
  const last = xff?.split(",").at(-1)?.trim();
  if (last) return last.slice(0, 64);
  return request.headers.get("x-real-ip")?.trim().slice(0, 64) || null;
}

/**
 * Seeded email + password sign-in (001 FR-005a). Plain form POST so it works
 * before hydration; answers 303 to `/app`, `/ops` or `/login?error=...`. The
 * api verifies the argon2id hash, rate limits and audits; this route only
 * writes the same non-demo `jr_session` an Entra ID sign-in writes.
 */
export async function POST(request: Request) {
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;

  if (!isPasswordLoginEnabled()) {
    return Response.json(
      {
        error: {
          code: "PASSWORD_LOGIN_DISABLED",
          message: "Password sign-in is disabled",
        },
      },
      { status: 403 },
    );
  }

  let email = "";
  let password = "";
  try {
    const form = await request.formData();
    email = String(form.get("email") ?? "").trim().toLowerCase();
    password = String(form.get("password") ?? "");
  } catch {
    return loginErrorRedirect(request, "invalid_credentials");
  }
  if (
    !email ||
    !password ||
    email.length > EMAIL_MAX_LENGTH ||
    password.length > PASSWORD_MAX_LENGTH
  ) {
    return loginErrorRedirect(request, "invalid_credentials");
  }

  try {
    const userId = passwordUserId(email);
    const body: PasswordLoginRequest = {
      email,
      password,
      clientIp: clientAddress(request),
    };
    const res = await internalFetch("/api/v1/auth/password", {
      method: "POST",
      signIn: true,
      identity: { userId, tenantId: null, demo: false },
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(15_000),
    });
    if (!res.ok) {
      const error = await toApiError(res);
      if (error.code === "INVALID_CREDENTIALS") {
        return loginErrorRedirect(request, "invalid_credentials");
      }
      if (error.code === "RATE_LIMITED") {
        return loginErrorRedirect(request, "rate_limited");
      }
      if (error.code === "PASSWORD_LOGIN_DISABLED") {
        return loginErrorRedirect(request, "password_unavailable");
      }
      console.error("Password sign-in refused by the api", error.status, error.code);
      return loginErrorRedirect(request, "password_failed");
    }
    const resolved = (await res.json()) as PasswordLoginResponse;
    const platformOps = isPlatformOpsAllowlisted(resolved.userId);
    await writeSession({
      userId: resolved.userId,
      provider: "password",
      email: resolved.email,
      name: resolved.displayName,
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
  } catch (error) {
    console.error("Password sign-in failed", error);
    return loginErrorRedirect(request, "password_failed");
  }
}

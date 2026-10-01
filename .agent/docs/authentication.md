# Authentication & Authorization

Last updated: 2026-10-01

The Next.js server owns every browser session. FastAPI never reads browser cookies: it trusts only calls from the web identity (verified Entra token) and derives the tenant from headers the web builds out of the signed session.

## 1. Sign-in Paths

| Flow | Entry point | Session identity | Notes |
| --- | --- | --- | --- |
| Microsoft Entra ID (workforce) | `GET /api/v1/auth/entra/start`, callback `app/api/auth/callback/azure-ad/route.ts` | `u-<hash of issuer and subject>`, provider `entra` | Needs `ENTRA_*` settings; without them the login page shows the option as unavailable and the start route redirects with `entra_unavailable`. |
| Email + password (seeded accounts, constitution v2.1.0) | `POST /api/v1/auth/password` (form), api `POST /api/v1/auth/password` | `u-<hash of "password" and the email>`, provider `password`, `demo: false` | Dev and hackathon only; `PASSWORD_LOGIN_ENABLED`; no sign-up or reset. |
| Demo login | `POST /api/v1/auth/demo` | `u-demo`, tenant `t-umkm-busari`, `demo: true` | Judge fallback; same-origin POST; flag-gated. |

There is no External ID, Google sign-in or self-service sign-up.

The Entra ID and demo flows call `resolveIdentity()` (`lib/actions/tenancy/tenancy.service.ts`), which posts to the api `POST /api/v1/identity/resolve` (the only call allowed before a session exists). The api upserts the user and, on first Entra ID sign-in of an email or domain in `SELLER_ALLOWLIST`, provisions a single-seller tenant (owner membership, plan `free`, starting grant) and audits it. The web then writes `jr_session` and redirects to `/app`, or to `/no-access` when there is no active tenant. The callback validates `state` and `nonce` cookies and requires a verified email (`unverified_email` otherwise).

### Password sign-in (001 FR-005a)

- Accounts are created only by `services/api/scripts/seed_password_users.py` (post-provision step `63-seed-password-users.py`): `seller@jagarupa.dev` (owner of `t-umkm-busari`) and `ops@jagarupa.dev` (no tenant, operator `u-g2e2l5huidrz5d3d7u3leyodqe`). The `users` document has `provider: "password"` and `passwordHash` (argon2id, `t=3, m=64 MiB, p=2`); passwords are never stored in plaintext. Generated passwords go to Key Vault `seed-password-seller` / `seed-password-ops`.
- The login form posts to `app/api/v1/auth/password/route.ts` (same origin, works before hydration). The route derives the user id from the email, calls the api with `signIn: true` and the web caller token, then writes `jr_session` with provider `password` exactly like the Entra callback (operator flag from `PLATFORM_OPS_ALLOWLIST`), and redirects to `/app`, `/ops/health` or `/no-access`.
- The api (`app/tenancy/password.py`) checks the flag, reserves a slot in two sliding windows (5 failures per 15 minutes per hashed email and per client address; successes release the slot), always runs one argon2 verify (a dummy hash for unknown emails), answers one generic 401 `INVALID_CREDENTIALS`, and audits every attempt as `auth.password_login` in the `_platform` partition (hashed email, outcome, reason). The tenant comes from the stored owner membership and is re-checked on every request like any other caller.
- Turning `PASSWORD_LOGIN_ENABLED` off hides the form, makes the web route and the api answer 403 `PASSWORD_LOGIN_DISABLED`, and makes the session decoder reject issued password cookies. Default: on in local development (`NODE_ENV` not production, `APP_ENV` development/dev/local); deployed dev sets it explicitly, pilot leaves it off.

## 2. Session Cookie

`lib/actions/auth/auth.repository.ts` writes the HTTP-only, same-site `jr_session` cookie: a base64url JSON payload plus an HMAC-SHA256 signature with `AUTH_SESSION_SECRET`.

- Payload (`lib/types/session.ts`): `v: 1`, `userId`, `provider` (`entra`, `password` or `demo`; `demo: true` only with provider `demo`), `email`, `name`, `activeTenantId` (or `null`), `demo`, `iat`, `exp`.
- TTL: 7 days, demo 12 hours. Roles are never stored in the cookie; read them from `GET /api/v1/me`.
- Production fails without `AUTH_SESSION_SECRET`; development derives a process-local fallback and logs a warning.
- `POST /api/v1/auth/logout` (same-origin) clears the cookie and returns to `/login`.
- Same-origin check (`enforceSameOrigin`, `lib/auth/request-security.ts`) guards the demo, password and logout routes and the BFF upload routes. A present `Origin` must exactly match (scheme, host, port) one of: `APP_ORIGINS`, `APP_URL`, `NEXT_PUBLIC_APP_URL`, the request URL origin, or the effective public origin (`X-Forwarded-Proto` + first `X-Forwarded-Host` only when `TRUST_PROXY=true`, else `Host`). Unsafe methods without `Origin` need `Sec-Fetch-Site: same-origin` or a `Referer` from an allowed origin. `ca-jr-web` sets `APP_ORIGINS` from its FQDN and `TRUST_PROXY=false` in Bicep (Container Apps passes a client-supplied `X-Forwarded-Host` through, so forwarded headers are not trusted there); local dev uses `APP_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`.

## 3. Route Protection

- `proxy.ts` redirects `/app` requests without a `jr_session` cookie to `/login` (optimistic only).
- `app/(seller)/app/layout.tsx` verifies the session and loads the tenant context through `getTenantContext()`; `UNAUTHENTICATED` goes to `/login`, `NO_ACCESS` or `TENANT_FORBIDDEN` go to `/no-access`.
- Route Handlers use `requireAuthenticatedUser()` (`lib/auth/require-auth.ts`), usually through `proxyToBackend()`.

## 4. Web to Api Trust

```mermaid
sequenceDiagram
    participant Web as internalFetch (web)
    participant Caller as get_caller (api)
    participant Ctx as get_tenant_context (api)
    participant DB as Cosmos tenants

    Web->>Web: read jr_session, drop inbound identity headers
    Web->>Caller: Bearer token (API_AUDIENCE) + X-JR-User-Id, X-JR-Tenant-Id, X-JR-Demo, X-Request-Id
    Caller->>Caller: verify JWKS signature, issuer, audience, trusted oid
    Caller->>Ctx: CallerIdentity (only after the token is valid)
    Ctx->>DB: load tenant + membership (every request)
    alt active member, tenant active
        Ctx-->>Web: handler runs with TenantContext
    else missing, removed or suspended
        Ctx-->>Web: 403 TENANT_FORBIDDEN (or NO_ACCESS without tenant)
    end
```

- The web acquires the token with `DefaultAzureCredential` for `${API_AUDIENCE}/.default` (managed identity `id-jr-web` in Azure, `az login` locally) and caches it (`lib/api-client/caller-token.ts`). Without `API_AUDIENCE` calls go without a token and the api answers 401.
- The api accepts only object ids in `API_TRUSTED_CALLER_OIDS` for issuer `AZURE_TENANT_ID` and audience `API_AUDIENCE`. Header formats are validated (`u-...`, `t-...`, `0|1`).
- Permissions: `TenantContext.require()` checks role permissions (`owner`: `runs.start`, `runs.cancel`, `settings.update`), else 403 `ROLE_FORBIDDEN`.

## 5. Demo Flag and Write Policy

`DEMO_LOGIN_ENABLED` is on unless its trimmed, case-insensitive value is `false` or `0` (web and api read it). Turning it off:

1. hides the demo option on `/login`;
2. makes `POST /api/v1/auth/demo` return 403;
3. makes the session decoder reject cookies with `demo: true`;
4. makes the api reject demo callers.

Demo sessions may read everything their tenant can read. Writes are limited to the allowlist in `lib/demo/demo.config.ts` (mirrored in `services/api/app/tenancy/context.py`): `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel`, `POST /api/v1/audit/demo-refusal`. `internalFetch` throws `DemoReadOnlyError` for any other write (surfaced as 403 `DEMO_READ_ONLY` in `ActionResult` or BFF responses) and reports it to the audit endpoint; the api refuses and audits the same writes independently. The api also rejects demo callers whose user or tenant is not `u-demo` / `t-umkm-busari`.

Feature 010 adds `POST /api/v1/approvals/{ap}/decisions`, `POST /api/v1/approvals/{ap}/clearances` and `POST /api/v1/notifications/read` to both allowlists (approval-time confirmations for demo supersede the 008 HTTP refusal). Retention and purge have no api path. Operator audit reads (`/api/v1/ops/audit/{tenantId}/*`) need `X-JR-Platform-Ops: 1` and the caller on `PLATFORM_OPS_ALLOWLIST`; tenant and demo sessions get `ROLE_FORBIDDEN`.

## Related Documentation

- [Architecture](architecture.md)
- [Server Actions](server-actions.md)
- [Backend](backend.md)

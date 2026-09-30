# Authentication & Authorization

Last updated: 2026-09-30

The Next.js server owns every browser session. FastAPI never reads browser cookies: it trusts only calls from the web identity (verified Entra token) and derives the tenant from headers the web builds out of the signed session.

## 1. Sign-in Paths

| Flow | Entry point | Session identity | Notes |
| --- | --- | --- | --- |
| Microsoft Entra ID (workforce) | `GET /api/v1/auth/entra/start`, callback `app/api/auth/callback/azure-ad/route.ts` | `u-<hash of issuer and subject>`, provider `entra` | Needs `ENTRA_*` settings; without them the login page shows the option as unavailable and the start route redirects with `entra_unavailable`. |
| Demo login | `POST /api/v1/auth/demo` | `u-demo`, tenant `t-umkm-busari`, `demo: true` | Judge fallback; same-origin POST; flag-gated. |

There is no email/password, External ID or Google sign-in.

Both flows call `resolveIdentity()` (`lib/actions/tenancy/tenancy.service.ts`), which posts to the api `POST /api/v1/identity/resolve` (the only call allowed before a session exists). The api upserts the user and, on first Entra ID sign-in of an email or domain in `SELLER_ALLOWLIST`, provisions a single-seller tenant (owner membership, plan `free`, starting grant) and audits it. The web then writes `jr_session` and redirects to `/app`, or to `/no-access` when there is no active tenant. The callback validates `state` and `nonce` cookies and requires a verified email (`unverified_email` otherwise).

## 2. Session Cookie

`lib/actions/auth/auth.repository.ts` writes the HTTP-only, same-site `jr_session` cookie: a base64url JSON payload plus an HMAC-SHA256 signature with `AUTH_SESSION_SECRET`.

- Payload (`lib/types/session.ts`): `v: 1`, `userId`, `provider` (`entra` or `demo`), `email`, `name`, `activeTenantId` (or `null`), `demo`, `iat`, `exp`.
- TTL: 7 days, demo 12 hours. Roles are never stored in the cookie; read them from `GET /api/v1/me`.
- Production fails without `AUTH_SESSION_SECRET`; development derives a process-local fallback and logs a warning.
- `POST /api/v1/auth/logout` (same-origin) clears the cookie and returns to `/login`.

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

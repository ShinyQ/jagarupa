# Authentication & Authorization

Last updated: 2026-09-19

The Next.js server owns all browser sessions and forwards trusted identity to FastAPI. Three sign-in paths share the same signed `template_session` cookie but produce distinct identities and permissions.

## 1. Session Types

| Flow               | Entry point                                                 | Session identity and role                                  | Notes                                                                                              |
| ------------------ | ----------------------------------------------------------- | ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Email              | `loginResultAction()` in `lib/actions/auth/auth.actions.ts` | `user:<normalized-email>`, `user`                          | Template-only email flow; it validates email format but does not verify the submitted password.    |
| Microsoft Entra ID | `GET /api/v1/auth/entra/start` and callback                 | `entra:<oid>`, `admin`                                     | Requires all `ENTRA_*` settings; callback exchanges the code and writes the common session cookie. |
| Demo Login         | `POST /api/v1/auth/demo`                                    | Fixed `user:demo`, `demo@mii.co.id`, `admin`, `demo: true` | Default-on controlled demo access with centralized mutation restrictions.                          |

`lib/actions/auth/auth.repository.ts` signs HMAC session payloads with `AUTH_SESSION_SECRET`, writes an HTTP-only, same-site cookie, and applies a seven-day TTL. Production startup paths that read or write a session fail if `AUTH_SESSION_SECRET` is absent; development derives a process-local fallback and logs a warning.

## 2. Demo Flag and Enforcement

`DEMO_LOGIN_ENABLED` is enabled unless its trimmed, case-insensitive value is `false` or `0`. Disabling it has three effects:

1. `app/(public)/login/page.tsx` hides the Demo Login button.
2. `app/api/v1/auth/demo/route.ts` returns 403.
3. `decodeSession()` rejects already-issued cookies marked `demo: true`.

The demo endpoint enforces same-origin requests before issuing the cookie. The fixed admin role exposes the complete navigation for evaluation; it does not grant unrestricted writes.

`lib/api-client/internal-fetch.ts` calls `assertDemoCanWrite()` for every backend request, including calls made directly by Server Actions. Demo sessions may use `GET`, `HEAD`, and `OPTIONS`, plus only these writes:

- `POST /api/v1/chat`
- `POST /api/v1/threads`
- `POST /api/v1/threads/{id}/messages`

Agent CRUD, thread deletion, file upload/deletion, and all other mutations throw `DemoReadOnlyError` and surface as HTTP/ActionResult 403 responses.

```mermaid
sequenceDiagram
    participant Browser
    participant DemoRoute as POST /api/v1/auth/demo
    participant Session as auth.repository.ts
    participant Internal as internalFetch
    participant API as FastAPI
    Browser->>DemoRoute: same-origin POST
    DemoRoute->>Session: writeDemoSession()
    Session-->>Browser: signed cookie with demo=true
    Browser->>Internal: authenticated read or write
    Internal->>Session: decode and validate flag
    alt read or allowlisted POST
        Internal->>API: forward request
    else other mutation
        Internal-->>Browser: 403 Demo mode is read-only
    end
```

## 3. Route Protection and Identity Propagation

`app/(authenticated)/layout.tsx` redirects missing or invalid sessions to `/login`. Server Actions use the shared auth/action wrappers as required by their domain. BFF handlers call `requireAuthenticatedUser()` and forward identity as `X-User-Id` and, where needed, `X-User-Email`; FastAPI does not read browser cookies.

Backend ingress must therefore be restricted to trusted callers. User-scoped repositories use `X-User-Id` to isolate thread and message records.

## 4. Microsoft Entra ID

The Microsoft button is always rendered by `app/(public)/login/login-client.tsx`. Configuration is validated only when `app/api/v1/auth/entra/start/route.ts` is requested; missing settings produce a `CONFIG_ERROR` response rather than hiding the button.

`lib/auth/entra.ts` builds the authorization URL, exchanges the callback code, and decodes identity claims. `app/api/auth/callback/azure-ad/route.ts` validates the state cookie, completes the exchange, writes the standard session, and redirects to `/home`.

Required frontend settings are `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, and `ENTRA_REDIRECT_URI`.

## Related Documentation

- [Architecture](architecture.md)
- [Server Actions](server-actions.md)
- [Development](development.md)

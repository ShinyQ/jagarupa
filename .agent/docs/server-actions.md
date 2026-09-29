# Server Actions & Mutation Patterns

Last updated: 2026-09-19

Next.js Server Actions are the default interface for page-oriented reads and mutations. Their domain slices call FastAPI directly through server-only `internalFetch`/`internalJson`; they do not loop through the browser-facing BFF.

## 1. Vertical Slices

Domains live under `lib/actions/<domain>/`, such as `analytics`, `auth`, `logs`, `models`, `playground`, and `users`:

1. `{domain}.actions.ts` exposes `use server` functions and wraps results.
2. `{domain}.service.ts` owns orchestration and calls `internalFetch` or `internalJson` when FastAPI owns the data.
3. `{domain}.repository.ts` is optional and is used only when the domain has a distinct persistence boundary; not every slice has one.
4. `{domain}.types.ts` defines domain contracts.

The existing actions cover reads and mutations: analytics/log/model/user reads, authentication, playground chat, example data, and demo background jobs.

## 2. `ActionResult<T>`

`lib/actions/action-result.ts` defines the actual discriminated union:

```typescript
export type ActionResult<T> =
  | { ok: true; data: T }
  | {
      ok: false;
      error: {
        message: string;
        code:
          "VALIDATION" | "NOT_FOUND" | "CONFLICT" | "FORBIDDEN" | "INTERNAL";
        referenceId?: string;
        fieldErrors?: Record<string, string[]>;
      };
    };
```

`withActionResult()` maps thrown errors into this envelope. Unexpected failures receive an `INTERNAL` code and server-side reference ID; clients use `unwrapActionResult()` only when exception-style handling is appropriate.

`withRequiredScopes()` composes the same result handling with an RBAC check. It loads the authenticated user, verifies every required scope through `requireScopes()`, and invokes the action callback only after authorization succeeds.

## 3. Server Action vs BFF Route

- **Server Action:** Use for internal RSC/form reads and mutations. Services call FastAPI directly through `internalFetch`/`internalJson`, which reject absolute URLs, add `X-Request-Id`, disable caching, and enforce the demo-session mutation policy.
- **BFF Route Handler:** Use when the browser or a library requires an addressable URL, including SSE chat, OAuth callbacks, thread-history adapters, uploads, and job streams. Shared proxy handlers use `proxyToBackend()`.

```mermaid
flowchart LR
    Page[RSC or form] --> Action[Server Action]
    Action --> Service[Domain service]
    Service --> Client[internalFetch/internalJson]
    Client --> API[FastAPI]
    Browser[Browser adapter/SSE] --> BFF[app/api/v1 route]
    BFF --> Client
```

## Related Documentation

- [Architecture](architecture.md)
- [Authentication](authentication.md)
- [Backend](backend.md)

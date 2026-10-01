# Error codes (frozen for 001)

Every api error body is `{"error": {"code": "<CODE>", "message": "<English fallback>", "details": {...}}}`. The web renders `errors.<CODE>` from `messages/{id,en}.json`; `message` is a developer fallback only.

| Code | HTTP | When | details |
|---|---|---|---|
| `UNAUTHENTICATED` | 401 | missing or invalid caller token or identity headers | |
| `INVALID_CREDENTIALS` | 401 | password sign-in failed (unknown email, wrong password or disabled account; one generic answer) | |
| `PASSWORD_LOGIN_DISABLED` | 403 | password sign-in called while `PASSWORD_LOGIN_ENABLED` is off | |
| `RATE_LIMITED` | 429 | more than 5 password sign-in attempts per email or client address in 15 minutes | |
| `NO_ACCESS` | 403 | user has no active membership in any tenant | |
| `TENANT_FORBIDDEN` | 403 | membership missing, removed, or tenant suspended | |
| `ROLE_FORBIDDEN` | 403 | role lacks the permission for the operation | `{required: string[]}` |
| `DEMO_READ_ONLY` | 403 | demo session attempted a write outside the allowlist | |
| `NOT_FOUND` | 404 | resource missing or owned by another tenant (no disclosure) | |
| `VALIDATION_ERROR` | 422 | body or parameter invalid | `{fields: {name: reason}}` |
| `INPUT_BLOCKED` | 422 | G1 input gate blocked the run | `{reasonCode, stage: "G1"}` |
| `G1_UNAVAILABLE` | 503 | G1 gate errored or timed out (fail closed) | |
| `INSUFFICIENT_CREDITS` | 402 | available balance below the estimate | `{available, required}` |
| `QUEUE_FULL` | 429 | tenant queue cap reached | `{maxQueuedRuns}` |
| `ENGINE_NOT_ALLOWED` | 422 | settings default not in allowed list, engine not in the platform catalog, or preview engine disabled | `{engine, reason}` |
| `RUN_NOT_CANCELLABLE` | 409 | run already terminal | `{state}` |
| `RUN_HISTORY_EXPIRED` | 410 | run exists but its events passed the 7 day TTL | |
| `SYSTEM_RESTART` | n/a | terminal event code when a run was interrupted by an api restart | |
| `INTERNAL_ERROR` | 500 | unexpected error | `{requestId}` |

Removed by descope (2026-09-30): `TIER_IMMUTABLE` (no tier), `LAST_ADMIN` (no members screen).

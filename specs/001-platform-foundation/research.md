# Research: Platform Foundation

Decisions that resolve the plan's technical unknowns. Sources: constitution v2.0.0 (banking / enterprise tier, External ID, Google sign-in, console, members and tenant switch hard-removed 2026-09-30), `docs/research/99-synthesis.md` (L3, L10, L11, L15), docs 12, 13, 17, 19, 20, `docs/deployment/00-conventions.md`, and the current template code.

## R1. Web to api trust channel (tenant only from the token)

- **Decision**: The web tier obtains an Entra access token for the api's app audience (`api://jr-api-{env}`) with its managed identity (`id-jr-web`, `DefaultAzureCredential`) and sends it as `Authorization: Bearer` on every `internalFetch` call, together with `X-JR-User-Id`, `X-JR-Tenant-Id` (absent before the person has a tenant), `X-JR-Demo` and `X-Request-Id`, all built by the server from the signed session cookie. The api validates the token (issuer, audience, signature via JWKS, `oid` in `API_TRUSTED_CALLER_OIDS`) before reading any `X-JR-*` header, then the `TenantContext` dependency loads the membership for (user, tenant) and fails with 403 if it is not active.
- **Rationale**: Keyless (constitution XI), verifiable by the api (FR-017), and the api still re-checks membership (FR-018). The ingress is internal as a second layer.
- **Alternatives considered**: HMAC-signed assertion with a shared key (adds a secret); trusting internal ingress alone (no verification, fails FR-017); forwarding the user's own Entra token (demo users have no Entra token, and the api audience differs).
- **Local development**: developers run web and api locally against `dev`; the web uses the developer's `az login` credential and the api trusts the developer `oid` listed in `API_TRUSTED_CALLER_OIDS`. Azure CLI must be pre-authorized on the api app registration (002).

## R2. Session model

- **Decision**: Keep the template's HMAC-signed HTTP-only cookie, renamed `jr_session`, payload `{v, userId, provider, email, name, activeTenantId, demo, iat, exp}`. Lifetime 7 days, 12 hours for demo. Roles are not stored; they are fetched from the api (`GET /api/v1/me`) per request and cached per request only. There is no tenant switch (a person owns at most one tenant).
- **Rationale**: Reuses proven code, no extra store; roles stay authoritative in Cosmos so revocation is immediate.
- **Alternatives**: storing roles in the cookie (stale after revocation); server-side sessions (extra Cosmos read).

## R3. Identity provider

- **Decision**: Microsoft Entra ID (workforce) is the only real sign-in, for every seller, via the existing auth code flow in `lib/auth/entra.ts` (authority from the 002 app registration, `organizations` by default; the allowlist match uses the verified `email`/`preferred_username` claim). The app registration uses a managed-identity federated identity credential. Entra External ID (email one-time passcode) and Google federation are removed by the 2026-09-30 descope.
- **Identity key**: `userId = "u-" + base32(sha256(iss + "|" + sub))[:26]`; demo is `u-demo`. No automatic linking by email across accounts.
- **Alternatives**: ACA built-in auth (cannot drive tenant provisioning and demo login); NextAuth/Auth.js (another dependency on a Next 16 app that already has working flows).

## R4. Seller allowlist and first sign-in provisioning

- **Decision**: App setting `SELLER_ALLOWLIST` (comma separated exact emails and `@domain` entries, case-insensitive) read by the api. On `POST /api/v1/identity/resolve` (server-only, called after every OIDC callback) the api upserts the user, and if the provider is `entra`, the user has no membership and the email is allowlisted, creates a UMKM tenant `t-u-<ulid>` with an owner membership, free-plan grant and audit entries. Idempotency: the user document in `users` is created with `If-None-Match`-style create and holds `provisionedTenantId`; a second concurrent call reads it instead of creating another tenant.
- **Alternatives**: allowlist in Cosmos with an editor (out of scope); open sign-up (rejected in clarification).

## R5. Cosmos layout and partitioning

- **Decision**: containers per Technical Context. `tenants` holds `tenant` and `membership` docs (pk `/tenantId`). `users` holds `user` docs (pk `/userId`) with `tenantId` pointing at the person's one tenant; the membership doc in `tenants` is authoritative. `runs`, `usage_ledger`, `audit` use hierarchical keys `/tenantId,/id`. `events` pk `/runId`, container TTL 604800 s, each event doc also stores `tenantId`. Repository base class requires a `TenantContext` for every tenant-owned operation and never issues cross-partition queries on user paths; system recovery (R9) is the only cross-partition query.
- **Rationale**: matches L11 and conventions; `/tenantId,/id` avoids the 20 GB logical partition limit.
- **Conventions update**: add `users` and `usage_ledger` to the Cosmos list in `docs/deployment/00-conventions.md` (002 provisions them).

## R6. Blob paths and SAS

- **Decision**: `blob_paths.resolve(ctx, purpose, relative)` returns `(container, blob_name)` = `(<purpose>, <tenantId>/<relative>)` for every tenant; `relative` is normalized and must not contain `..` or leading `/`. `issue_read_sas(ctx, container, blob)` re-checks the prefix against `ctx` and issues a user delegation SAS for that blob only, expiry 15 minutes. No uploads in this feature; the helper and its tests are the contract for later features.

## R7. Run lifecycle and event store

- **Decision**: `RunService.admit()` performs tenant context, permission, G1 gate, credit reservation, queue placement (FR-039); writes the run doc (`queued`), appends `run.accepted` (seq 1) and returns 202 within the request. A background `asyncio` task per run waits for a queue slot, emits `run.started`, calls the `RunKind.execute(ctx, emit)` and finishes with exactly one terminal event. `EventStore.append(run_id, type, data)` takes a per-run `asyncio.Lock`, assigns `seq = last + 1`, writes to Cosmos with id `<runId>:<seq>` (create fails on duplicates, making seq unique even across restarts), then publishes to in-memory subscribers. Payloads are capped at 16 KB and never contain binary data.
- **SSE**: `GET /api/v1/runs/{runId}/events` checks run ownership via `runs` (tenant partition) first (404 otherwise), reads `Last-Event-ID` (non-numeric treated as 0), replays stored events with `seq > last`, then tails live; `sse-starlette` with `ping=15`, sends `retry: 1000`, closes after `RUN_STREAM_MAX_SECONDS=200` or after the terminal event. Expired history (run exists, events gone) returns 410 `RUN_HISTORY_EXPIRED`.
- **BFF**: `app/api/v1/runs/[id]/events/route.ts` uses `proxyToBackend(..., { responseMode: "stream", timeoutMs: 210000, headers: { "Last-Event-ID": ... } })`, `dynamic = "force-dynamic"`, no buffering headers.
- **Client**: `use-run-events` wraps `EventSource` (the browser resends `Last-Event-ID` automatically on reconnect), de-duplicates by seq, stops on terminal events.
- **Alternatives**: in-memory buffer only (lost on restart); Web PubSub or change feed (pilot scale).

## R8. Frozen SSE envelope

- **Decision**: JSON Schema draft 2020-12 `run-event.v1.schema.json`: required `{v: 1, id: string(seq), runId, seq >= 1, type (enum of registered types), ts (date-time UTC), data (object)}`, `additionalProperties: false`; per-type payloads selected by a nested `if/then/else` chain on `type` (flat objects, no `anyOf`, `oneOf` or `allOf`). Core types: `run.accepted`, `run.started`, `run.progress`, `status.waiting_quota`, `guardrail.blocked`, `run.succeeded`, `run.failed`, `run.cancelled`. New types need a schema PR (MINOR bump to `v1` enum is additive; breaking changes create `v2`). SSE `event:` field equals `type`, `id:` equals `seq`.

## R9. Restart recovery and cancellation

- **Decision**: on api startup, a system query over `runs` finds `queued`/`running` docs, appends `run.failed` `{reason: "system_restart"}`, refunds credits, marks `failed`. Cancel (`POST /runs/{id}/cancel`) sets a cancel flag; queued runs end immediately with full refund; running kinds check the flag between steps and end with `run.cancelled`, settling actual usage so far.
- **Update 2026-10-04 (finalize through an outage)**: during a dev DNS outage a campaign failed correctly, but the refund read and the terminal write hit the same outage, and the single finalize attempt left the run `running` with its admission slot held (the next run waited in the queue) until a restart. A failed run's finalization now retries with backoff (2, 5, 15, 30, 60 and 120 s, about 4 minutes); refund and terminal write stay idempotent (closed ledger entries, `active.pending` replays only the terminal write). After the last attempt, restart recovery still ends the run.

## R10. Credits ledger

- **Decision**: `usage_ledger` holds append-only entries (`grant`, `reserve`, `settle`, `refund`, `adjust`) and one `balance` doc per tenant `{available, reserved, etag}`. Reserve = read balance, check `available >= amount`, replace with `If-Match` ETag (retry up to 5 on 412), then write the `reserve` entry; settle/refund symmetrically. Insufficient funds return 402 `INSUFFICIENT_CREDITS` with `{available, required}`. Nightly reconciliation not needed at hackathon scale; a test asserts `available == sum(grant+adjust) - sum(settle) - open reserves`.
- **Pricing config** (`config/platform.yaml`, no tier keys): plans `free: {weight: 1, maxActiveRuns: 1, maxQueuedRuns: 3, grantCredits: 20}` and `demo: {weight: 1, maxActiveRuns: 1, maxQueuedRuns: 3, grantCredits: 200}`, run kind prices `self_test: 1` (later kinds add preview 1, final 4 per doc 19). The demo tenant is seeded with 200 credits.
- **Alternatives**: transactional batch across entry and balance (same logical partition works with HPK only when both share the full key; a balance doc per tenant keeps it simple).

## R11. Weighted fair queue

- **Decision**: in-process `FairQueue` with per-tenant FIFO sub-queues and virtual-time weighted fair queuing (`finish = max(vt, last_finish[tenant]) + 1/weight`), global concurrency `RUN_GLOBAL_CONCURRENCY` (default 2), per-tenant concurrency, queue caps and weight from the tenant's plan in `platform.yaml` (equal by default; queue full returns 429 `QUEUE_FULL`). Waiting runs get `status.waiting_quota {position}` when enqueued and when position changes. Interface: `enqueue(ticket) -> position`, `async acquire(ticket)`, `release(ticket)`, `cancel(ticket)`. Later features reuse it for image quota by acquiring per-engine slots.

## R12. G1 input gate hook

- **Decision**: `InputGate` protocol `async check(GateInput{tenant, userId, runKind, text_fields, locale}) -> GateDecision{allow, reasonCode, gateVersion}`; default `AllowAllGate` (version `g1-noop-1`) records a decision on the run doc. Runner wraps with a 5 s timeout; exception or timeout means block `G1_UNAVAILABLE` (fail closed). Blocked admissions return 422 `INPUT_BLOCKED` before any reservation, so no run is created.

## R13. i18n

- **Decision**: `next-intl` in "without i18n routing" mode: locale from cookie `jr_locale` (`id`|`en`), else tenant default from context, else `id`. `messages/id.json` and `messages/en.json` with namespaces (`common`, `auth`, `seller`, `runs`, `tenancy`, `errors`). Api errors carry `code`; the web maps `errors.<CODE>` keys. `scripts/check-i18n.mjs` fails on key mismatch and on em dashes; `eslint-plugin-i18next` `no-literal-string` (jsx-text-only mode) on `app/` and `components/` (excluding `components/ui`, which takes text via props). Rupiah via `Intl.NumberFormat("id-ID", {style: "currency", currency: "IDR", maximumFractionDigits: 0})` normalized to `Rp25.000`.
- **Alternatives**: `next-i18next` (pages router era); hand-rolled dictionary (no ICU plurals).

## R14. PWA and seller surface

- **Decision**: `app/manifest.ts` (name "JagaRupa", `display: standalone`, `start_url: /app`, theme `#037EC5`, 192/512 and maskable icons), `public/sw.js` registered from the seller layout only, caching the offline page and static icons, network-first navigation with `/offline` fallback (no data caching). Seller shell: top header with tenant name and language toggle, bottom nav (Beranda, Proses, Akun; later features add Pustaka and Buat, max 5). At desktop widths the template NavDrawer + top bar show the same destinations (Beranda, Proses, Akun; settings open from Akun); there is no separate console. The seller layout calls `getTenantContext()` and redirects to `/login` or `/no-access` when needed. JS budget checked with `next build` output for `/app` routes (script in CI reads `.next` build manifest sizes).

## R15. Contract checks in CI

- **Decision**: `services/api/scripts/export_openapi.py` imports the app without startup side effects (lifespan skipped; settings allow missing Azure config only in `JR_EXPORT_OPENAPI=1`) and writes `contracts/openapi/api.snapshot.json` (sorted keys). `tests/contract/test_openapi_snapshot.py` diffs live vs committed; `test_event_schema.py` validates `contracts/events/examples/*.json` and events emitted by a self-test run executed with test doubles; `scripts/lint-mcp-schemas.mjs` walks `contracts/mcp/**/*.json` (and later `services/mcp/**/schemas`) failing on `anyOf`/`oneOf`/`allOf`, with a negative fixture test. `lib/api-client/generated/schema.d.ts` is regenerated from the snapshot (`openapi-typescript contracts/openapi/api.snapshot.json`) so typecheck catches drift. New CI job `contracts` (uv + bun, no Azure) plus existing `frontend` job; `e2e` PR job removed.

## R16. Config guardrails

- **Decision**: pydantic settings with validators: `CHAT_REASONING_EFFORT` in {`low`,`medium`,`high`,`xhigh`} (default `xhigh`); `JUDGE_REASONING_EFFORT`, `FALLBACK_REASONING_EFFORT` in {`low`,`medium`,`high`} (default `high`); any value `max` or any deployment/model name containing `gpt-6-astra` in `AOAI_DEPLOYMENT_*`/`IMAGE_DEPLOYMENTS` fails startup. Image engine catalog from `config/image_engines.yaml` filtered by `IMAGE_MODELS_ENABLED` and `IMAGE_ALLOW_PREVIEW_MODELS`. Template multi-provider settings (OpenAI, Anthropic, Bedrock, `default_provider`) are removed.

## R17. Demo policy

- **Decision**: `lib/demo/demo.config.ts` allowlist becomes: `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel`, and the internal `POST /api/v1/audit/demo-refusal`. Demo identity `u-demo` (`demo@jagarupa.local`, display "Juri Demo"); one seeded membership: owner in `t-umkm-busari` (the only demo tenant). The api also enforces demo restrictions: when `X-JR-Demo: 1`, only the same operations are accepted and the tenant must be `t-umkm-busari` (defense in depth). Demo refusals are audited: the api records its own refusals, and `internalFetch` reports web-tier refusals with a fire-and-forget `POST /api/v1/audit/demo-refusal` (allowlisted for demo) plus a `jagarupa.demo_refused` span.

## R18. Observability

- **Decision**: `configure_azure_monitor()` when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set; spans `jr.run.admit`, `jr.run.execute`, `jr.credits.reserve|settle|refund`, `jr.queue.wait`, attributes `jagarupa.tenant`, `jagarupa.run`, `jagarupa.run_kind`, `jagarupa.outcome`. No prompts or PII in attributes.

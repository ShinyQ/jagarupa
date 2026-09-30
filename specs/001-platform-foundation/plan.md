# Implementation Plan: Platform Foundation

**Branch**: `001-platform-foundation` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-platform-foundation/spec.md`

## Summary

Turn the MII Template Dashboard into the JagaRupa platform skeleton. Strip chat, agents, playground, example, chat-usage dashboards and items/hello (web and api). Replace the email/password template sign-in with Microsoft Entra ID (workforce) for everyone, and keep demo login as a flag-gated judge fallback bound to the single seeded tenant `t-umkm-busari`. Add the multi-tenancy core in FastAPI (a tenant resolver dependency that re-checks membership on every request; tenant id only from the verified session, forwarded by the web tier over a verified server-to-server channel), Cosmos repositories keyed by `/tenantId` first, a tenant-scoped Blob path helper, tenant settings (no tier) and seller allowlist auto-provisioning on first Entra ID sign-in (owner-only, single-seller tenants; no members screen, no tenant switch). Serve one seller surface (mobile-first PWA under `/app`, usable on desktop), Fluent 2 pure flat, Bahasa default with English toggle via `next-intl` message files. Build the shared run lifecycle: `POST /api/v1/runs` returns `202 {runId}`, in-process job registry, events persisted to Cosmos `events` (pk `/runId`, TTL 7 days) with monotonic `seq`, SSE in the api and BFF proxy `app/api/v1/runs/[id]/events` resumable via `Last-Event-ID`, closing at about 200 s, frozen JSON Schema envelope, credits ledger (reserve, settle, refund), weighted fair queue, and a fail-closed G1 input gate hook. Add a platform self-test run kind and CI contract checks (OpenAPI snapshot diff, SSE schema validation, MCP `anyOf` lint, i18n key parity, cross-tenant tests) that need no Azure.

Descope (2026-09-30, constitution v2.0.0): banking / enterprise tier, console, bank roles, members screen, External ID, Google sign-in, bank demo tenant, tenant switch and every `tier` field are removed. Scope totals: 62 active functional requirements (5 removed: FR-006, FR-015, FR-015a, FR-022, FR-029) and 91 active tasks (7 removed: T030, T035, T066, T071, T072, T074, T075).

## Technical Context

**Language/Version**: TypeScript 5 on Next.js 16 App Router + React 19 (bun 1.3.9); Python 3.11+ for FastAPI (uv).

**Primary Dependencies**: Web: Next.js 16, React 19, Tailwind CSS v4, Radix/shadcn primitives (existing `components/ui`), `next-intl` (new), `eslint-plugin-i18next` (new, `no-literal-string`), `openapi-typescript` (existing). Api: FastAPI, pydantic-settings, `sse-starlette` (existing), `azure-cosmos` + `azure-identity` (existing), `azure-storage-blob` (new, path helper and user delegation SAS), `PyJWT[crypto]` (new, verify the web caller token), `azure-monitor-opentelemetry` (new), `jsonschema` (new), `pytest` + `pytest-asyncio` + `httpx` (new, dev). Agent Framework packages stay pinned (`agent-framework-core`, `agent-framework-foundry`) for later features; `agent-framework-anthropic`, `-bedrock`, `-declarative` and `-openai` are removed with the chat domain.

**Storage**: Azure Cosmos DB NoSQL serverless (db `jr`): `tenants` (pk `/tenantId`), `users` (pk `/userId`), `runs` (HPK `/tenantId,/id`), `events` (pk `/runId`, TTL 604800 s), `usage_ledger` (HPK `/tenantId,/id`), `audit` (HPK `/tenantId,/id`). Blob Storage paths via a tenant path helper (container `<purpose>`, prefix `<tenantId>/...`). Template containers (chat, threads, thread files, agents, chat_usage, user_directory) are dropped.

**Testing**: pytest (contract, tenancy, lifecycle, credits, queue) using in-process test doubles of the repository protocols (test fixtures only, never a runtime mode); `@pytest.mark.live` variants against the real `dev` Cosmos run on main once 002 provisions it. Web: `bun run typecheck`, `bun run lint`, `bun run build`, `scripts/check-i18n.mjs`. The Playwright happy path is adapted to demo login but runs only on main/manual against `dev` (workflow owned by 002).

**Target Platform**: Azure Container Apps (`ca-jr-web` external, `ca-jr-api` internal ingress, max 1 replica) in Indonesia Central; browsers: mid-range Android Chrome (seller PWA), desktop Edge/Chrome (same seller surface).

**Project Type**: Web application (Next.js web + BFF, FastAPI api) in one repository.

**Performance Goals**: run admission p95 under 2 s; seller home usable within 3 s after sign-in on 4G; SSE keep-alive every 15 s, self-close at 200 s.

**Constraints**: 240 s ACA ingress cap; seller first-load JS at most 200 KB compressed; no browser to api traffic; keyless Azure access (managed identity); api single replica (in-memory registry and live fan-out); no mock mode; no em dashes; all UI copy in `messages/id.json` and `messages/en.json`.

**Scale/Scope**: hackathon scale: 1 demo tenant plus allowlisted sellers (tens); up to 20 concurrent admissions in tests; about 8 screens (sign-in, no-access, offline, seller home, runs list, run detail, account, settings).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Page data and mutations via Server Actions in `lib/actions/<domain>/`; only the SSE proxy `app/api/v1/runs/[id]/events` and OAuth start/callback routes are Route Handlers, via `proxyToBackend()`/`internalFetch`. Api ingress internal (002). Runs return `202 {runId}`; resumable SSE backed by Cosmos events; self-close at 200 s. No credentials in client code. | Pass |
| II | Tenancy From the Token | Active tenant lives only in the signed session cookie; the web forwards it as `X-JR-Tenant-Id` only together with a verified caller token; the api `TenantContext` dependency re-checks membership on each request; bodies, queries and browser headers never carry tenant (BFF builds fresh headers; inbound `X-JR-*` dropped). Cosmos pk starts at `/tenantId` (events by `/runId` with ownership check first); Blob helper enforces the tenant prefix; per-blob SAS at most 15 min. Cross-tenant negative suite in CI. Credits reserved at admission and settled at end; weighted fair queue. | Pass |
| III | Rules as Data, Code Before Models | Queue weight, concurrency, credit prices, grants and the engine catalog are YAML config (per plan and run kind); there is no tier field or tier branch anywhere. One seller surface. No rules packs in this feature. | Pass |
| IV | Real Product Fidelity | Not touched (no generation). | N/A |
| V | Brand Guardian Order | Not touched. | N/A |
| VI | Exact Text Is Typeset | Not touched. | N/A |
| VII | Anti AI-Slop by Construction | Fluent 2 pure flat tokens on the seller surface; `Sparkles` and AI-magic icons removed from nav; no gradients, glows or shimmer; motion at most 250 ms with reduced-motion support; review step in tasks. | Pass |
| VIII | Channel Packs | Not touched. | N/A |
| IX | Model and Cost Ceilings | Settings validator refuses `max` effort, Sol above `high`, and any `gpt-6-astra` deployment at startup (FR-061). Engine catalog default `gpt-image-2`, tenant default + allowlist, preview engines gated by `IMAGE_ALLOW_PREVIEW_MODELS`. Ledger ready for later `usage` actuals. | Pass |
| X | Observability and Auditability | OTel spans with `jagarupa.tenant`, `jagarupa.run`, `jagarupa.outcome` (no tier attribute) exported to App Insights; `audit` container for tenant creation, settings, G1 blocks and demo refusals. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos, Blob and web-to-api caller tokens. Deviation: session cookie signing key in Key Vault, see Complexity Tracking. G1 hook at admission, fail closed. Demo flag, single fixed demo tenant `t-umkm-busari`, read-mostly allowlist in `internalFetch`. Data stores in Indonesia Central; processing-outside-Indonesia notice at first sign-in. | Pass (justified deviation) |
| XII | Bahasa First, i18n | `next-intl`, `id` default, `en` toggle, all copy in message files; key parity and `i18next/no-literal-string` in CI; seller PWA mobile-first and usable on desktop, Fluent 2 pure flat. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Frozen `contracts/` (OpenAPI snapshot, run event schema v1, MCP lint); CI runs lint, typecheck, build, contract checks and cross-tenant tests without Azure; template PR smoke suite and `SKIP_DATABASE` removed; e2e against `dev` only on main/manual (002). Test doubles live only in tests. | Pass |
| XIV | No Em Dashes | Em-dash check script added to CI over code, docs, specs and message files. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; the XI deviation is justified below.

## Project Structure

### Documentation (this feature)

```text
specs/001-platform-foundation/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml                 # api surface for this feature (frozen)
│   ├── run-event.v1.schema.json     # frozen SSE envelope + core event types
│   ├── examples/                    # one valid example per core event type
│   └── error-codes.md               # stable error codes and HTTP statuses
├── checklists/
└── tasks.md
```

### Source Code (repository root)

```text
contracts/                               # repo-level frozen contracts consumed by CI
├── openapi/api.snapshot.json            # generated from FastAPI, diffed in CI
├── events/run-event.v1.schema.json
├── events/examples/*.json
└── mcp/                                 # MCP tool schemas (empty now; linted)

app/
├── (public)/login/                      # sign-in: Microsoft (Entra ID), demo; language toggle
├── (public)/no-access/
├── offline/                             # PWA offline fallback
├── (seller)/app/                        # seller PWA: home, runs/[id], account, settings
├── api/auth/callback/azure-ad/          # Entra ID callback (existing, adapted)
├── api/v1/auth/{demo,entra/start,logout}/
├── api/v1/runs/[id]/events/route.ts     # SSE BFF proxy
├── manifest.ts                          # PWA manifest
└── layout.tsx                           # NextIntl provider, theme

components/
├── layout/                              # shell (trimmed, desktop side nav for the seller surface), language-toggle
├── seller/                              # seller shell: bottom-nav, seller-header
├── runs/                                # run-timeline, run-status-badge, self-test-launcher
├── tenancy/                             # settings-form, credit-balance
└── ui/                                  # design system primitives (unchanged)

lib/
├── actions/{auth,tenancy,runs,credits}/ # Server Actions
├── api-client/                          # internalFetch (caller token + X-JR-* headers), generated schema
├── auth/                                # session, entra, require-auth
├── bff/proxy.ts                         # stream mode for runs SSE
├── demo/                                # flag, demo identity, write allowlist
├── i18n/                                # next-intl request config, locale cookie, Rp formatter
├── hooks/use-run-events.ts              # EventSource with Last-Event-ID resume
├── nav/                                 # seller menu
└── types/
messages/{id,en}.json

public/sw.js, public/icons/*

services/api/
├── app/
│   ├── api/v1/{identity,me,tenant,credits,engines,runs,audit}.py
│   ├── core/{config,caller_auth,errors,telemetry}.py
│   ├── tenancy/{context,models,repository,service,blob_paths,allowlist}.py
│   ├── runs/{models,registry,service,events,sse,recovery}.py
│   ├── runs/kinds/{base,self_test}.py
│   ├── credits/{ledger,repository,pricing}.py
│   ├── queue/fair_queue.py
│   ├── guardrails/input_gate.py
│   └── db/cosmos.py
├── config/{platform.yaml,image_engines.yaml}
├── scripts/{seed_demo_tenants.py,export_openapi.py,sync_cosmos.py}
└── tests/{contract,tenancy,runs,credits,queue}/

scripts/{check-i18n.mjs,lint-mcp-schemas.mjs,check-no-em-dash.sh}
e2e/                                     # demo-login happy path (runs on main/manual via 002)
```

Removed: `app/(authenticated)/*` (agents, chat, playground, example, analytics, models, users, logs, home, settings; replaced by the seller surface), `app/api/v1/{admin,agents,chat,threads,capabilities,hello,items,jobs,auth/login,auth/me}`, `components/{agents,assistant-ui,chat,feedback/job-progress-panel.tsx}`, `lib/{agents,chat,dashboard-context.tsx}`, `lib/actions/{example,playground,analytics,logs,models,users,jobs}`, `lib/hooks/useJobStream.ts` (superseded by `use-run-events.ts`), `services/api/agents/`, `services/api/app/domains/chat/`, `services/api/app/api/v1/{agents,analytics,hello,items,logs,models,thread_files,threads,users}.py`, `services/api/app/repositories/{message,thread,usage,user}_repository.py`, `services/api/app/services/{hello_service,usage_metrics}.py`, `services/api/scripts/seed_dummy_data.py`, `e2e/chat.spec.ts`, the `e2e` PR job in `.github/workflows/ci.yml`. Kept: `/health` (api) and `app/api/v1/health` (web liveness).

**Structure Decision**: Keep the template's single repository with Next.js at the root and FastAPI in `services/api`. Replace `app/(authenticated)` with one route group (`(seller)` at `/app`) whose layout resolves the tenant context once through a Server Action and redirects to `/login` or `/no-access` when needed. New FastAPI code is organized as vertical slices (`tenancy`, `runs`, `credits`, `queue`, `guardrails`). Frozen contracts live in a repo-level `contracts/` directory so later features and CI share one copy.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| XI: session signing key `AUTH_SESSION_SECRET` is a secret (Key Vault, referenced by ACA through managed identity) | Stateless signed HTTP-only session cookies need a symmetric key held by the web app | A Key Vault sign call per request adds latency and cost on every page; a server-side session store adds a Cosmos read per request and another container |
| Test doubles of repository protocols in `services/api/tests` | Contract and cross-tenant tests must run on every PR without Azure (XIII) | The Cosmos emulator lacks reliable hierarchical partition key support in CI; doubles are test fixtures only, never a runtime mode, and the same tests run live against `dev` on main |

# Project Overview: JagaRupa

Last updated: 2026-09-30

## Introduction

**JagaRupa** is an on-brand campaign image studio for Indonesian UMKM sellers only (single-seller tenants, phone first). Banking / enterprise features and any tier concept were removed by constitution v2.0.0. The repository was seeded from the MII Template Dashboard; feature 001 (`specs/001-platform-foundation`) removed the template chat, agents, playground, threads, file search and chat-usage dashboards (home, analytics, models, users, logs) and built the platform skeleton that later features extend. Feature 001 produces no imagery; campaign generation arrives with feature 006.

## Core Architecture

1. **Web (Next.js 16 App Router)**: React 19, Tailwind CSS v4, Radix primitives, `next-intl`. One seller surface under `/app`: a mobile-first installable PWA with bottom navigation that also works on desktop (side navigation from `md` up). Server Actions serve page data; a few Route Handlers under `app/api/v1/*` exist only where a URL is required.
2. **Api (FastAPI, Python 3.11+, `services/api`)**: internal ingress only. Vertical slices for tenancy, runs, credits, the fair queue and the G1 input gate.
3. **Data**: Azure Cosmos DB NoSQL serverless (db `jr`) and Blob Storage with tenant-prefixed paths, accessed keyless (managed identity, or `az login` locally).

## What feature 001 delivers

- **Sign-in**: Microsoft Entra ID (workforce). Emails or domains in `SELLER_ALLOWLIST` get a UMKM tenant (owner membership, plan `free`) on first sign-in; others land on `/no-access`. Demo login is a flag-gated judge fallback into the seeded tenant `t-umkm-busari`.
- **Tenancy from the token**: the active tenant lives only in the signed `jr_session` cookie. The web sends an Entra caller token plus `X-JR-*` headers; the api verifies the token and re-checks the membership on every request (`TenantContext`).
- **Seller surface**: home (credit balance, self-test launcher, recent runs), runs list, run detail with live timeline, account (language, theme, sign out) and settings (tenant locale, image engine default and allowed engines). Plus `/login`, `/no-access` and `/offline`.
- **Run lifecycle**: `POST /api/v1/runs` returns `202 {runId}`; events persisted with a monotonic `seq`; resumable SSE through the BFF, self-closing at about 200 s; restart recovery; cancel. The `self_test` run kind exercises the lifecycle without any model call.
- **Credits and fair queue**: per-tenant ledger (reserve, settle, refund) and a weighted fair queue driven by YAML plan data.
- **G1 input gate hook**: called at admission, fails closed; real checks plug in later.
- **i18n**: English default UI, Bahasa Indonesia toggle (constitution v2.2.0; generated seller copy stays Bahasa-first), all copy in `messages/{id,en}.json`.
- **Frozen contracts and CI**: OpenAPI snapshot, run event schema v1, MCP schema lint, i18n parity, em-dash check, seller bundle budget and cross-tenant tests on every PR, no Azure needed.

## Interaction Flow

```mermaid
sequenceDiagram
    participant User
    participant Web as Next.js (Server Action / BFF)
    participant Api as FastAPI
    participant DB as Cosmos DB

    User->>Web: Start self-test on /app
    Web->>Api: POST /api/v1/runs (caller token + X-JR-* from jr_session)
    Api->>Api: Verify token, TenantContext, G1 gate, reserve credits
    Api->>DB: runs + run.accepted event
    Api-->>Web: 202 {runId}
    User->>Web: Open /app/runs/{id} (EventSource)
    Web->>Api: GET /api/v1/runs/{id}/events (Last-Event-ID)
    Api-->>Web: SSE replay + live events, close at about 200 s
    Web-->>User: Timeline updates, reconnects resume by seq
```

## Further Reading

- [Architecture](architecture.md)
- [Authentication](authentication.md)
- [Backend](backend.md)
- [Server Actions](server-actions.md)
- [Development](development.md)
- [Brand & UI Guidelines](brand-guidelines.md)
- Deployment conventions: `docs/deployment/00-conventions.md`

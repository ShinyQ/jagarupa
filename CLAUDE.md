# CLAUDE.md: JagaRupa

See AGENTS.md first (JagaRupa rules take precedence over anything below; AGENTS.md is the fuller playbook).

## Project notes

Assistant context and playbook for working on this repository.

## Project Summary

**JagaRupa** is an on-brand campaign image studio for Indonesian UMKM sellers only (constitution v2.0.0: no banking / enterprise tier). It is seeded from the MII Template Dashboard; feature 001 (`specs/001-platform-foundation`) removed the template chat, agents, playground, threads, file search and chat-usage dashboards and built the platform skeleton.

### Core Architecture

1. **Web**: Next.js 16 App Router + React 19 + Tailwind CSS v4 + Radix UI + `next-intl`. One seller surface under `/app` (mobile-first installable PWA, usable on desktop).
2. **Server transport**: Server Actions (`lib/actions/<domain>/`) by default; Route Handlers under `app/api/v1/*` only where a URL is required (run SSE proxy, OAuth, demo sign-in, logout, health). Both reach FastAPI through `lib/api-client/internal-fetch.ts`.
3. **Api**: FastAPI (Python 3.11+) in `services/api`, internal ingress only. Slices: `tenancy`, `runs`, `credits`, `queue`, `guardrails`. Agent Framework workflows arrive with feature 006.
4. **Data**: Azure Cosmos DB NoSQL serverless (db `jr`: `tenants`, `users`, `runs`, `events`, `usage_ledger`, `audit`) and Blob Storage with tenant-prefixed paths. Keyless access; no local-storage fallback, no mock mode.

### Key Capabilities (feature 001)

- **Sign-in**: Microsoft Entra ID (workforce) for sellers; allowlisted emails (`SELLER_ALLOWLIST`) get a single-seller tenant on first sign-in. Seeded email + password accounts (`seller@jagarupa.dev`, `ops@jagarupa.dev`; dev and hackathon only, `PASSWORD_LOGIN_ENABLED`) get the same non-demo session. Demo login is a flag-gated judge fallback.
- **Tenancy**: the active tenant lives only in the signed `jr_session` cookie. `internalFetch` sends an Entra caller token plus `X-JR-User-Id`, `X-JR-Tenant-Id`, `X-JR-Demo`, `X-Request-Id`; the api verifies the token, then its `TenantContext` dependency re-checks the membership on every request.
- **Run lifecycle**: `POST /api/v1/runs` returns `202 {runId}`; events are persisted in Cosmos `events` with a monotonic `seq`; the SSE stream is resumable via `Last-Event-ID` through the BFF (`app/api/v1/runs/[id]/events`) and closes at about 200 s; runs left open by a restart are failed and refunded. Platform self-test run kind.
- **Credits and queue**: per-tenant ledger (reserve at admission, settle or refund at the end); weighted fair queue across tenants; fail-closed G1 input gate hook at admission.
- **i18n**: English default UI, Bahasa Indonesia toggle (generated seller copy stays Bahasa-first); all copy in `messages/id.json` and `messages/en.json`.
- **Contracts**: frozen OpenAPI snapshot, run event schema v1 and MCP schema lint in `contracts/`, checked in CI without Azure.
- **Design**: JagaRupa design language Terakota v2 (spec 017, replaced Fluent 2 / MII blue). Pure flat (no shadows or blur; solid fills + 1px lines, overlays `border-border-strong`, modal backdrops `bg-scrim`, 2px clay outline `focus-ring`); clay `#C8502D` and teal `#0E7C7B` color blocks on white work surfaces, espresso `#1F1A17` ink and rail, crimson for danger; Bricolage Grotesque titles + Onest UI + JetBrains Mono IDs; one primary action per screen, 44px touch targets; no gradients, glows, purple, sparkle or emoji icons. Mandated blocks: `StatCard`, `DataTableShell` + `PaginationBar`, `components/charts/`, `PageContainer`/`PageHeader`. See `.agent/docs/brand-guidelines.md` and the generated `DESIGN.md`.
- **Demo access**: `DEMO_LOGIN_ENABLED` on unless `false` or `0`. Demo sessions are user `u-demo` in tenant `t-umkm-busari`; reads are allowed, writes only `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel` and `POST /api/v1/audit/demo-refusal`; everything else is 403 `DEMO_READ_ONLY`.

## Flow & Guardrails

```text
Browser -> Next.js UI -> Server Action / BFF -> FastAPI (internal) -> Cosmos DB / Blob
```

1. **Browser never calls FastAPI directly.** Always a Server Action or a BFF route.
2. **Tenant only from the verified session.** Never from bodies, queries, browser headers or tool args; `internalFetch` strips inbound `X-JR-*`, `X-User-*`, `X-Tenant-*` and `Authorization` headers.
3. **Keep BFF routes thin.** Transport only, via `proxyToBackend()` in `lib/bff/`.
4. **Vertical slices:** `lib/actions/*` for web orchestration and `services/api/app/<slice>/` for api logic.
5. **Single-home rule:** shared types in `lib/types/`, hooks in `lib/hooks/`, primitives in `components/ui/` (no app imports). No root-level `types/`, `hooks/`, or `contexts/`.
6. **No credentials in client code; no runtime mock mode** (test doubles only in `services/api/tests`).
7. **Demo writes are guarded twice:** `lib/demo/demo.config.ts` in the web and `services/api/app/tenancy/context.py` in the api.
8. **Always update documentation.** Keep `.agent/docs/*` aligned with architectural changes.

## Important Paths

- **Seller surface**: `app/(seller)/app/` (home, `runs`, `runs/[id]`, `account`, `settings`); guard in `app/(seller)/app/layout.tsx`; cookie gate in `proxy.ts`
- **Public pages**: `app/(public)/login/`, `app/(public)/no-access/`, `app/offline/`, `app/manifest.ts`
- **Auth routes**: `app/api/v1/auth/{demo,entra/start,logout}/`, `app/api/auth/callback/azure-ad/`
- **Run SSE proxy**: `app/api/v1/runs/[id]/events/route.ts`, client hook `lib/hooks/use-run-events.ts`
- **Session**: `lib/actions/auth/auth.repository.ts` (`jr_session`)
- **Caller transport**: `lib/api-client/internal-fetch.ts`, `lib/api-client/caller-token.ts`
- **i18n**: `lib/i18n/`, `messages/{id,en}.json`
- **UI**: `components/{seller,runs,tenancy,layout,ui}/`
- **Api**: `services/api/main.py`, `services/api/app/api/v1/`, `services/api/app/{core,tenancy,runs,credits,queue,guardrails}/`, `services/api/app/services.py`
- **Config data**: `services/api/config/{platform,image_engines}.yaml`
- **Contracts**: `contracts/` (see `contracts/README.md`)
- **Infra and deploy (feature 002)**: `azure.yaml`, `infra/` (`main.bicep`, `modules/`, `hooks/jrhooks/`, `scripts/`, `bootstrap/`; quickstart `infra/README.md`), `Dockerfile.web`, `services/api/Dockerfile`, `services/mcp/`, `.github/workflows/deploy.yml`, `e2e/dev/`

## Commands

**Web:**

```bash
bun install
bun run dev
bun run typecheck
bun run lint
bun run build
bun run test:unit                    # web unit tests (bun test ./lib)
node scripts/check-i18n.mjs
node scripts/lint-mcp-schemas.mjs
bash scripts/check-no-em-dash.sh
node scripts/check-seller-bundle.mjs   # after build; seller first-load JS <= 200 KB
bun run gen:api                        # web types from contracts/openapi/api.snapshot.json
```

**Api:**

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
uv run ruff check . && uv run pytest -q
uv run python -m scripts.export_openapi
uv run python -m scripts.seed_demo_tenants
uv run python -m scripts.sync_cosmos --dry-run
```

CI (`.github/workflows/ci.yml`) runs all of the above checks on every PR without Azure, plus `mcp`, `infra`, `workflow-guard` and `ci-gate` (the single required check). There is no App Service and no publish profile (`cd.yml` is gone): feature 002 deploys to Azure Container Apps in `RG-RnD-JagaRupa` with azd, and `.github/workflows/deploy.yml` (OIDC, environment `dev`) runs on push to `main`, then the Playwright `e2e/dev/` happy path.

**Deploy (azd; see `infra/README.md`):**

```bash
azd env new dev --subscription c0f8e8db-df85-4636-89a4-6f7f749a9791 --location indonesiacentral
azd env set AZURE_RESOURCE_GROUP RG-RnD-JagaRupa
azd env set JR_OWNER you@company && azd env set JR_SELLER_ALLOWLIST you@company
azd provision --preview && azd provision
azd deploy --all                           # or: azd deploy web | api | mcp
infra/scripts/grant-rbac.sh                # Owner only, when JR_DEPLOY_ROLE_ASSIGNMENTS=false
infra/bootstrap/create-pipeline-identity.sh --repo ShinyQ/jagarupa --env dev
infra/scripts/teardown.sh --env dev        # keeps RG-RnD-JagaRupa; never azd down
```

`JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) gates every ARM role assignment; until an Owner grants them the apps run placeholder images. Keys are never a fallback.

## Environment Configuration

Names follow `docs/deployment/00-conventions.md`.

**Web (`.env.local`):**

- `INTERNAL_API_URL` (FastAPI host)
- `AUTH_SESSION_SECRET` (required in production; signs `jr_session`)
- `DEMO_LOGIN_ENABLED` (default-on; `false` or `0` hides demo login and invalidates demo cookies)
- `PASSWORD_LOGIN_ENABLED` (seeded email + password login, constitution v2.1.0; unset = on outside production builds, `false` for pilot)
- `NEXT_PUBLIC_APP_URL`
- `API_AUDIENCE` (api App ID URI for the caller token)
- `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REDIRECT_URI`
- `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` (Azure: client id of `id-jr-web`, federated credential `mi-id-jr-web` on `jr-web-dev`, no secret) or `ENTRA_CLIENT_SECRET` (local developer registration only)
- `APPLICATIONINSIGHTS_CONNECTION_STRING` (optional)

**Api (`services/api/.env`):**

- `APP_ENV`
- `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE`
- `AZURE_STORAGE_BLOB_ENDPOINT`
- `AZURE_TENANT_ID`, `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS`
- `SELLER_ALLOWLIST`, `DEMO_LOGIN_ENABLED`, `PASSWORD_LOGIN_ENABLED`
- `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM`, `IMAGE_ALLOW_PREVIEW_MODELS`
- `CHAT_REASONING_EFFORT`, `JUDGE_REASONING_EFFORT`, `FALLBACK_REASONING_EFFORT`
- `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS`
- `JR_AUTH_MODE` (`identity` default; `keys` is the constitution v2.3.0 dev-only exception while issue #30 is open, with `AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY`)
- `APPLICATIONINSIGHTS_CONNECTION_STRING` (optional)

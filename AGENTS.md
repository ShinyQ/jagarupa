# AGENTS.md: JagaRupa

**Read first:** this repo is JagaRupa, seeded from the MII Template Dashboard. Feature 001 (platform foundation) replaced the template chat, agents, playground and dashboards with the JagaRupa seller surface, tenancy and run lifecycle; the playbook below describes that code. JagaRupa-specific rules take precedence:

- Spec-driven: every feature goes through GitHub Spec Kit (`/speckit.*` in `.github/agents` and `.github/prompts`); follow `.specify/memory/constitution.md` and the active `specs/NNN-*/` artifacts.
- Names, regions, models, env vars: `docs/deployment/00-conventions.md` is the source of truth (prefix `jr`, RG `RG-RnD-JagaRupa`).
- Scope: UMKM sellers only; banking / enterprise tier is hard-removed (constitution v2.0.0). Where research docs mention banks, OJK or tiers, the constitution wins.
- Product and design decisions: `docs/research/99-synthesis.md`; flows: `docs/architecture/overall-flow.md`.
- Never use em dashes in code, comments, docs, commits or UI copy.
- Prefer the `rtk` wrapper for git.

---

## Project playbook

Agent assistant playbook for working on this repository.

## Project Overview

**JagaRupa** is an on-brand campaign image studio for Indonesian UMKM sellers (single-seller tenants, phone first). Feature 001 delivers the platform skeleton every later feature builds on: sign-in, tenancy, the seller PWA, English-default i18n with Bahasa Indonesia, the shared run lifecycle (admission, fair queue, credits, resumable SSE) and frozen contracts checked in CI. It generates no imagery yet (campaign generation arrives with feature 006).

- **Brand:** JagaRupa design language **Terakota v2** (spec 017, replaced the inherited Fluent 2 / MII-blue look): **pure flat** (no shadows, blur, gradients or glows; solid fills and 1px lines), clay `#C8502D` (primary) and teal `#0E7C7B` (secondary, positive) as color blocks on white work surfaces over a warm `#F7F3EF` canvas, espresso `#1F1A17` ink and desktop rail, crimson `#B4232F` for danger. Radii 12px controls, 16px cards, 20px sheets. Fonts: Bricolage Grotesque (titles, KPIs) + Onest (UI) + JetBrains Mono (IDs). Rules and token mapping: `.agent/docs/brand-guidelines.md`; generated visual record: `DESIGN.md`. MII appears only as a builder credit.
- **Surface:** one seller surface under `/app` (mobile-first PWA with bottom nav, side nav from `md` up). No enterprise console, no tenant switch, no members screen.

## Architecture

```
Browser  ->  Next.js UI  ->  Server Actions / BFF (app/api/v1/*)  ->  FastAPI (internal)  ->  Cosmos DB / Blob
```

1. **Presentation (Next.js 16 App Router)**: React 19, Tailwind CSS v4, Radix primitives, `next-intl`.
2. **Server transport**: Server Actions in `lib/actions/<domain>/` and a few Route Handlers in `app/api/v1/*`. Both call FastAPI only through `internalFetch` (`lib/api-client/internal-fetch.ts`), which drops inbound identity headers and builds fresh ones from the signed `jr_session` cookie: `Authorization: Bearer <Entra token of the web identity for API_AUDIENCE>`, `X-JR-User-Id`, `X-JR-Tenant-Id`, `X-JR-Demo`, `X-Request-Id`.
3. **Api (FastAPI, `services/api`)**: verifies the caller token (JWKS, issuer, audience, trusted `oid`) before reading any `X-JR-*` header, then builds a `TenantContext` that re-checks the membership on every request. Vertical slices: `tenancy`, `runs`, `credits`, `queue`, `guardrails`.

Hosting is Azure Container Apps in `RG-RnD-JagaRupa` (`ca-jr-web` external, `ca-jr-api` internal ingress with exactly 1 replica, `ca-jr-mcp` external behind `x-api-key`), provisioned by feature 002 with azd and Bicep (`azure.yaml`, `infra/`, quickstart `infra/README.md`). There is no App Service target and no publish profile: the inherited `cd.yml` is gone and `.github/workflows/deploy.yml` (OIDC, GitHub environment `dev`) deploys on push to `main`. Access to Cosmos, Blob, Key Vault and AI is keyless (managed identity or `az login`); keys are never a fallback.

### Guardrails

1. Browser never calls FastAPI directly: always a Server Action or a BFF route.
2. Tenant comes only from the verified session. Never read tenant ids from bodies, queries, browser headers or tool args; the api ignores anything but the server-built headers behind a verified caller token.
3. Keep BFF routes thin: transport only via `proxyToBackend()` (`lib/bff/proxy.ts`).
4. Business logic lives in `lib/actions/<domain>/` (web orchestration) and `services/api/app/<slice>/` (api).
5. No credentials in client code. No mock mode at runtime: test doubles live only in `services/api/tests`.
6. All UI copy lives in `messages/id.json` and `messages/en.json` (no literal JSX strings outside `components/ui/`).
7. Contracts in `contracts/` are frozen; change them deliberately and regenerate (see Contracts).

### Data access convention (BFF route vs Server Action)

- **Server Action (default)**: page reads and mutations (`auth`, `tenancy`, `runs`, `credits`, `preferences`). Returns `ActionResult<T>`.
- **BFF Route Handler**: only when a URL is required: the run SSE proxy `app/api/v1/runs/[id]/events`, OAuth start/callback, demo sign-in, logout and web health.

### Where code lives (single-home rule)

One category, one home. Do not reintroduce root-level `types/`, `hooks/`, or `contexts/`.

- Shared types: `lib/types/` · Shared hooks: `lib/hooks/` · i18n helpers: `lib/i18n/` · Nav: `lib/nav/`
- Feature server logic: `lib/actions/<domain>/` · Feature UI: `components/<domain>/` (`seller`, `runs`, `tenancy`)
- Design-system primitives: `components/ui/` (must not import app/feature code) · App shell: `components/layout/`
- Cross-cutting plumbing: `lib/` (`api-client`, `auth`, `bff`, `config`, `demo`)

## Key Paths

| Area | Path |
| --- | --- |
| Seller surface (home, runs, run detail, account, settings) | `app/(seller)/app/` |
| Seller layout guard (session, tenant, redirects) | `app/(seller)/app/layout.tsx` |
| Sign-in, no-access, offline | `app/(public)/login/`, `app/(public)/no-access/`, `app/offline/` |
| Optimistic cookie gate for `/app` | `proxy.ts` |
| Auth routes | `app/api/v1/auth/{demo,entra/start,logout}/`, `app/api/auth/callback/azure-ad/` |
| Run SSE BFF proxy | `app/api/v1/runs/[id]/events/route.ts` |
| PWA manifest, service worker | `app/manifest.ts`, `public/sw.js`, `components/seller/sw-register.tsx` |
| Session cookie (`jr_session`) | `lib/actions/auth/auth.repository.ts` |
| Caller headers + demo policy | `lib/api-client/internal-fetch.ts`, `lib/api-client/caller-token.ts`, `lib/demo/demo.config.ts` |
| Run events hook (Last-Event-ID resume) | `lib/hooks/use-run-events.ts` |
| i18n config and messages | `lib/i18n/`, `messages/{id,en}.json` |
| Api entry, routers | `services/api/main.py`, `services/api/app/api/v1/` |
| Tenant context | `services/api/app/tenancy/context.py`, `services/api/app/core/caller_auth.py` |
| Run lifecycle | `services/api/app/runs/` (`service`, `events`, `sse`, `recovery`, `kinds/self_test`) |
| Credits ledger, fair queue, G1 gate | `services/api/app/credits/`, `services/api/app/queue/fair_queue.py`, `services/api/app/guardrails/input_gate.py` |
| Campaign engine (006: workflow, executors, hooks, agents, G3) | `services/api/app/campaign/`, `services/api/app/guardrails/{input_gate,tool_output}.py`, `services/api/app/runs/kinds/{campaign,campaign_replay}.py` |
| Campaign planner (014; entry from Studio and home, nav stays at 5) | `app/(seller)/app/planner/`, `components/planner/`, `lib/actions/planner/`, `lib/planner/`, `lib/types/planner.ts`, `services/api/app/planner/`, `services/api/config/{moment_calendar,planner}.yaml`, `contracts/planner/` |
| Studio (006) | `app/(seller)/app/studio/`, `components/campaign/`, `lib/actions/campaign/` |
| Rules packs and compliance (008: packs, engine, hook, confirmations, playbook) | `services/api/app/rules/` (`playbook/`), `services/api/rules_packs/`, `services/api/app/api/v1/rules.py`, `services/api/scripts/publish_rules_packs.py`, `contracts/rules/` |
| Eval and observability (016) | `services/api/app/{eval,telemetry}/`, `services/api/evals/`, `lib/telemetry/`, `app/(ops)/`, `app/(public)/rate/`, `contracts/{eval,telemetry,monitoring}/`, `infra/monitoring/alert-rules.yaml`, `infra/modules/ops/alerts.bicep` |
| Platform config (plans, prices, engines) | `services/api/config/{platform,image_engines}.yaml` |
| Frozen contracts | `contracts/` (`openapi/`, `events/`, `mcp/`) |
| CI, CD | `.github/workflows/ci.yml` (`ci-gate` is the single required check), `.github/workflows/deploy.yml` |
| azd project, Dockerfiles | `azure.yaml`, `Dockerfile.web`, `services/api/Dockerfile`, `services/mcp/Dockerfile` |
| Infra (Bicep, hooks, scripts) | `infra/main.bicep`, `infra/main.parameters.json`, `infra/modules/{app,ai,search,entra,rbac,ops}/`, `infra/hooks/jrhooks/`, `infra/scripts/`, `infra/bootstrap/create-pipeline-identity.sh`, `infra/README.md` |
| MCP server | `services/mcp/` |
| Dev e2e (deployed `dev`) | `e2e/dev/`, `playwright.config.ts` (project `dev`, `E2E_BASE_URL`) |

## Commands

**Web (bun):**

```bash
bun install
bun run dev
bun run typecheck
bun run lint
bun run build
bun run test:unit                    # web unit tests (bun test ./lib)
node scripts/check-i18n.mjs          # id/en key parity, error codes present, no em dashes
node scripts/lint-mcp-schemas.mjs    # no anyOf/oneOf/allOf in contracts/mcp
bash scripts/check-no-em-dash.sh     # em-dash check over code, docs, specs, messages
node scripts/check-seller-bundle.mjs # seller first-load JS <= 200 KB (after build)
bun run gen:api                      # regenerate lib/api-client/generated/schema.d.ts from the snapshot
```

**Api (uv):**

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
uv run ruff check . && uv run pytest -q
uv run python -m scripts.export_openapi       # regenerate contracts/openapi/api.snapshot.json
uv run python -m scripts.seed_demo_tenants    # idempotent demo tenant t-umkm-busari + u-demo
uv run python -m scripts.sync_cosmos --dry-run
```

CI (`.github/workflows/ci.yml`) runs on every PR without Azure: web job (em-dash check, i18n parity, MCP lint, typecheck, lint, build, seller bundle budget) and api job (ruff, pytest over `tests/contract`, `tests/tenancy`, `tests/runs`, `tests/credits`, `tests/queue` with `JR_EXPORT_OPENAPI=1`), plus `mcp`, `infra` (Bicep build and lint, shellcheck, hadolint, actionlint, conventions, hook tests, gitleaks), `workflow-guard` and `ci-gate` (the single required check). CD is `.github/workflows/deploy.yml` (feature 002).

**Deploy (azd, feature 002; see `infra/README.md`):**

```bash
azd env new dev --subscription c0f8e8db-df85-4636-89a4-6f7f749a9791 --location indonesiacentral
azd env set AZURE_RESOURCE_GROUP RG-RnD-JagaRupa
azd env set JR_OWNER you@company && azd env set JR_SELLER_ALLOWLIST you@company
azd provision --preview && azd provision   # preprovision preflight, Bicep, postprovision data-plane steps
azd deploy --all                           # or: azd deploy web | api | mcp
infra/scripts/grant-rbac.sh                # Owner only, when JR_DEPLOY_ROLE_ASSIGNMENTS=false
infra/bootstrap/create-pipeline-identity.sh --repo ShinyQ/jagarupa --env dev
infra/scripts/teardown.sh --env dev        # keeps RG-RnD-JagaRupa; never azd down
```

`JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) gates every ARM role assignment; until an Owner grants them (RBAC Administrator on the RG, or `grant-rbac.sh`) the apps run placeholder images. Sign-in is Entra ID workforce (`jr-web-dev`, no client secret, federated credential `mi-id-jr-web`) plus demo login only.

## Environment Variables

Names follow `docs/deployment/00-conventions.md`.

**Web (`.env.local`, from `.env.example`):**

| Variable | Purpose |
| --- | --- |
| `INTERNAL_API_URL` | Private URL of the FastAPI api |
| `AUTH_SESSION_SECRET` | HMAC key for the `jr_session` cookie (required in production) |
| `DEMO_LOGIN_ENABLED` | Demo login; on unless `false` or `0` |
| `PASSWORD_LOGIN_ENABLED` | Seeded email + password login (dev and hackathon only); unset = on outside production builds |
| `NEXT_PUBLIC_APP_URL` | Public URL of the web app |
| `API_AUDIENCE` | Api App ID URI; the web requests `${API_AUDIENCE}/.default` with `DefaultAzureCredential` |
| `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REDIRECT_URI` | Entra ID (workforce) seller sign-in |
| `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` | Azure only: client id of `id-jr-web`; its token is the federated client assertion (no secret) |
| `ENTRA_CLIENT_SECRET` | Local developer registration only (never in Azure) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Optional OTel export |

**Api (`services/api/.env`, from `.env.example`):**

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | `development` or `production` |
| `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE` | Keyless Cosmos (db `jr`: `tenants`, `users`, `runs`, `events`, `usage_ledger`, `audit`) |
| `AZURE_STORAGE_BLOB_ENDPOINT` | Tenant-prefixed blob paths, per-blob user delegation SAS |
| `AZURE_TENANT_ID`, `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS` | Caller token verification (issuer, audience, trusted object ids) |
| `SELLER_ALLOWLIST` | Emails and `@domain` entries provisioned a tenant on first Entra ID sign-in |
| `DEMO_LOGIN_ENABLED` | Accept demo callers (tenant `t-umkm-busari`) |
| `PASSWORD_LOGIN_ENABLED` | `POST /api/v1/auth/password` (argon2id, 5 failures per email or address per 15 min); unset = on when `APP_ENV` is `development`, `dev` or `local` |
| `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM`, `IMAGE_ALLOW_PREVIEW_MODELS` | Image engine catalog and allowlist |
| `CHAT_REASONING_EFFORT`, `JUDGE_REASONING_EFFORT`, `FALLBACK_REASONING_EFFORT` | Effort ceilings validated at startup (never `max`, Sol at most `high`, no `gpt-6-astra`) |
| `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS` | Fair queue slots (2), SSE self-close (200 s) |
| `JR_AUTH_MODE` | `identity` (default, keyless) or `keys` (constitution v2.3.0 dev-only exception while issue #30 is open; needs `AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY`; factory `app/core/azure_auth.py`) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Optional OTel export |

The api refuses to start without Cosmos and caller-trust settings; there is no `SKIP_DATABASE` or mock mode.

### Demo-session policy

`DEMO_LOGIN_ENABLED` is default-on. Setting it to `false` or `0` hides the demo option, makes `POST /api/v1/auth/demo` return 403, invalidates issued demo cookies, and makes the api reject demo callers.

### Password login (constitution v2.1.0)

Third auth source next to Entra ID and demo: operator-seeded accounts only (`services/api/scripts/seed_password_users.py`, post-provision step `63-seed-password-users.py`), argon2id hashes in the `users` container, no sign-up. `seller@jagarupa.dev` owns `t-umkm-busari`; `ops@jagarupa.dev` (`u-g2e2l5huidrz5d3d7u3leyodqe`) has no tenant and opens `/ops` when on `PLATFORM_OPS_ALLOWLIST`. The web route `app/api/v1/auth/password/route.ts` writes the same non-demo `jr_session` (provider `password`) as Entra ID. Passwords live in Key Vault `seed-password-seller` / `seed-password-ops`. Flag `PASSWORD_LOGIN_ENABLED` (off for pilot).

Demo sessions use user `u-demo` bound to the single seeded tenant `t-umkm-busari` (12 hour cookie). Reads are allowed; the write allowlist (web `lib/demo/demo.config.ts`, mirrored in `services/api/app/tenancy/context.py`) is only `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel` and `POST /api/v1/audit/demo-refusal`. Every other write returns 403 `DEMO_READ_ONLY` and is audited.

### Contracts

`contracts/openapi/api.snapshot.json` (diffed by `tests/contract/test_openapi_snapshot.py`), `contracts/events/run-event.v1.schema.json` + `examples/` (validated by `tests/contract/test_event_schema.py`), `contracts/mcp/` (linted, flat schemas only). Error codes: `specs/001-platform-foundation/contracts/error-codes.md`, `services/api/app/core/errors.py`, `messages/*.json` (`errors.*`). After changing the api surface run `export_openapi` then `bun run gen:api`. See `contracts/README.md`.

## Memories

You have a long term memory in `.agent/memory`. If you need to search past works or summaries, you can look up into the `.agent/memory/README.md` file.

## Conventions

- **Development phase.** No need to think about supporting old features or preparing backward compatibility.
- **Data persistence.** Cosmos DB behind repository protocols (see `services/api/app/tenancy/repository.py`, `runs/repository.py`, `credits/repository.py`); tests swap in in-process doubles. Tenant-owned containers use hierarchical pk `/tenantId,/id`.
- **Rules as data.** Queue weights, concurrency, credit prices, grants and the engine catalog live in `services/api/config/*.yaml`. No tier field anywhere.
- **Package managers.** For JavaScript/TypeScript use `bun` (`bun help`); for Python use `uv` (`uv help`).
- **Session logging.** After each meaningful work session, update both `.agent/memory/YYYY-MM-DD.md` and `.agent/memory/README.md` to keep the daily index in sync with the log file.
- **UI components.** Prefer ShadCN/Radix UI primitives. Use the `shadcn` CLI to add new components. Reuse existing `components/ui/*` before creating variants.
- **i18n.** `next-intl`, English (`en`) default UI, Bahasa Indonesia (`id`) toggle stored in the `jr_locale` cookie (fallback: tenant locale, then `en`; missing keys fall back to English). Generated seller copy stays Bahasa-first (constitution v2.2.0, XII). Add every key to both message files.
- **Design system (mandated building blocks).** Build summary rows from `components/ui/stat-card.tsx`, data lists from `components/data/data-table-shell.tsx` + `pagination-bar.tsx`, and charts from the theme-aware wrappers in `components/charts/` (read `--chart-*` tokens, never hardcode colors; good = teal, bad = crimson, never clay for bad). Follow the JagaRupa design language with **pure flat** surfaces: no `shadow-*`, `backdrop-blur`, `glass`/`acrylic` or inline `boxShadow` (all shadow tokens are `none`); clay and teal own whole regions (header blocks, verdict blocks, StatCard `variant="block"`) on white `bg-card` surfaces with 1px `border-border`, never scattered accents on a cream ground; floating overlays use a solid surface + 1px `border-border-strong`, modal backdrops use `bg-scrim`; hover = one step darker fill, pressed = two steps, selected = clay outline or clay tint; one primary (clay) action per screen; 44px minimum touch targets (48px primary on mobile); type ramp `text-caption|body|subtitle|title3|title2|title1|large-title` (titles in Bricolage Grotesque); `focus-ring` (2px clay outline) for keyboard focus; lucide icons at 1.75 stroke; no gradients, glows, purple, sparkle or emoji icons. Token names are still Fluent-era (values remapped); a planned codemod renames them, so check the role-to-token table. Use `PageContainer`/`PageHeader` for page rhythm. Support both light + dark themes. See `.agent/docs/brand-guidelines.md` and `DESIGN.md`.
- **Before starting work.** Read `.agent/guidelines/README.md` for application patterns (realtime integration, secrets, RBAC, etc.) if it exists.
- **[MUST FOLLOW]** Before giving a final response, use `ask_user` tool to get feedback from the user for further enhancements. ALWAYS `ask_user` until the user says it is DONE.

## Docs Index

Detailed architecture and integration documentation lives in `.agent/docs/`:

| File | Topic |
| --- | --- |
| `overview.md` | What JagaRupa feature 001 delivers, request flow |
| `architecture.md` | Tiers, caller headers, tenancy, run lifecycle, SSE, demo policy |
| `tech-stack.md` | Web and api technology choices |
| `authentication.md` | Entra ID and demo sign-in, `jr_session`, caller token, `TenantContext` |
| `agents-and-tools.md` | Removed in feature 001 (Agent Framework workflows arrive with 006) |
| `ai-integration.md` | Removed in feature 001 (Agent Framework workflows arrive with 006) |
| `backend.md` | FastAPI slices, api surface, Cosmos layout, credits, queue, G1 gate |
| `server-actions.md` | Action slices, `ActionResult` envelope, error codes, Action vs BFF route |
| `brand-guidelines.md` | JagaRupa design language (Terakota v2): colors, token mapping, typography, shell, patterns, UI rules |
| `development.md` | Local setup, commands, tests, contracts, CI |
| `folder-structure.md` | Directory tree and important files |
| `azure-deployment.md` | Feature 002 deployment summary: azd, Bicep, Container Apps, role assignment gate, CD |
| `baseline.md` | Product and technical baseline, architectural changelog |

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

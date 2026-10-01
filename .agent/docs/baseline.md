# Baseline Specification

Last updated: 2026-09-30

Engineering baselines for **JagaRupa**. The constitution (`.specify/memory/constitution.md`, v2.0.0) is authoritative; this page summarizes what the code enforces after feature 001.

## 1. Product Baseline

- JagaRupa is an on-brand campaign image studio for Indonesian UMKM sellers only. No banking / enterprise tier, no tier field, no enterprise console.
- One seller surface under `/app`: mobile-first installable PWA, usable on desktop, English by default with a Bahasa Indonesia toggle (v2.2.0; Bahasa-first until 2026-10-02), Fluent 2 pure flat, anti AI-slop (no gradients, glows, shimmer or sparkle icons).
- Long-running work is a run: admitted with `202 {runId}`, queued fairly, paid with credits, streamed as resumable SSE.

## 2. System & Integration Baseline

- **Web:** Next.js 16 (App Router), React 19, TypeScript, `next-intl`. Client components only for interactive leaves; seller first-load JS at most 200 KB gzip.
- **Api:** Python 3.11+, FastAPI, internal ingress, single replica (in-process run registry, queue and live fan-out).
- **Transport:** the browser never calls the api. Server Actions and the few Route Handlers call it only through `internalFetch`, which sends a verified Entra caller token plus server-built `X-JR-*` headers.
- **No mock mode:** the api refuses to start without Azure settings; test doubles live only in `services/api/tests`.

## 3. Data & Security Baseline

- **Tenancy from the token:** tenant only from the signed `jr_session` cookie, forwarded as `X-JR-Tenant-Id` behind a verified caller token; membership re-checked on every request; never from bodies, queries, browser headers or tool args.
- **Partitioning:** Cosmos partition keys start at `/tenantId` (events by `/runId` after an ownership check); Blob paths start with the tenant id; SAS per blob, at most 15 minutes.
- **Keyless:** managed identity for Cosmos, Blob and web-to-api tokens. The only secret is `AUTH_SESSION_SECRET` (Key Vault in Azure).
- **Demo:** flag-gated (`DEMO_LOGIN_ENABLED`), single fixed tenant `t-umkm-busari` and user `u-demo`, read-mostly write allowlist enforced in the web and the api, refusals audited; disabling the flag invalidates issued demo cookies.
- **Model ceilings:** startup refuses `max` effort, Sol above `high` and any `gpt-6-astra` deployment.
- **Audit and telemetry:** `audit` container for tenant creation, settings, G1 blocks and demo refusals; OTel spans carry only `jagarupa.*` attributes.

## 4. Quality Baseline

Every PR runs, without Azure: typecheck, lint (including `i18next/no-literal-string`), build, seller bundle budget, i18n key parity, MCP schema lint, em-dash check, ruff, and pytest contract, tenancy (cross-tenant), runs, credits and queue suites. Contracts in `contracts/` are frozen and changed deliberately.

## 5. Architectural Change Log

### 2026-09-30 Feature 002 (infra and deploy)

- Replaced the inherited App Service Bicep, ZIP-deploy scripts and `cd.yml` with `azure.yaml`, `infra/` (native-resource Bicep at resource-group scope into `RG-RnD-JagaRupa`, `jrhooks` pre/post-provision hooks, scripts, pipeline identity bootstrap) and `.github/workflows/deploy.yml`; `ci-gate` is the single required check.
- Web, api and mcp run on Azure Container Apps (`ca-jr-api` internal, 1 replica); sign-in is Entra ID workforce (`jr-web-dev`, federated credential, no secret) plus demo login. ARM role assignments are gated by `JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) until an Owner grants them. See `infra/README.md` and `azure-deployment.md`.

### 2026-09-30 Feature 001 (platform foundation)

- Removed the template chat, agents, playground, example, threads, file search, jobs, items/hello and chat-usage dashboards (home, analytics, models, users, logs) in web and api, plus `SKIP_DATABASE`, the template Cosmos containers and `seed_dummy_data.py`.
- Replaced email/password sign-in with Microsoft Entra ID (workforce) and allowlisted seller provisioning; kept demo login bound to `t-umkm-busari`. Session cookie renamed to `jr_session`.
- Added the api caller token check and `TenantContext`, tenant repositories, settings, audit and Blob path helper.
- Added the run lifecycle (202 admission, event store with `seq`, resumable SSE via the BFF, 200 s close, restart recovery, cancel), credits ledger, weighted fair queue, G1 input gate hook and the `self_test` run kind.
- Added the seller PWA (`/app`), `next-intl` with Bahasa default and English toggle, and frozen contracts with CI checks. Automatic deploys disabled; deployment moves to feature 002.

## Inherited template history

> The entries below describe the MII Template Dashboard before feature 001. Most of the features they mention (chat, agents, playground, threads, file search, analytics, models, users, logs, command palette) no longer exist.

#### 2026-09-19 Updates

- **Persistence Ownership:** The assistant-ui history adapter persists message rows through `POST /api/v1/threads/{thread_id}/messages`; FastAPI chat completion records telemetry only.
- **Demo Mutation Boundary:** Added one-click demo sessions with decode-time revocation and a centralized read-mostly mutation policy in `lib/demo/`.
- **Deployment Identity:** Bicep now uses separate Linux B2 frontend/backend plans and managed identity by default, including Cosmos/OpenAI RBAC and disabled Cosmos local auth.
- **Theme Initialization:** `app/layout.tsx` reads the server-side `theme` cookie and emits the initial `.dark` class; there is no inline pre-paint script.
- **Tool Registry Layout:** Tool implementations live in `app/domains/chat/tools/`, exports in `tools/__init__.py`, and bindings in `tool_registry.py`.

#### 2026-07-08 Updates

- **Enterprise-Grade Redesign:** Rebuilt the dashboard onto a shared design system. New mandated building blocks: `components/ui/stat-card.tsx` (KPI tile), theme-aware Recharts wrappers under `components/charts/` (lazy-loaded via `charts/lazy.tsx`, each reading `--chart-*` tokens with `sr-only` data-table fallbacks), a named elevation scale (`shadow-elevation-1|2|3`), and `PageContainer`/`PageHeader` page rhythm. Home, Analytics, Models, Agents, and Users pages were rebuilt on these. See `brand-guidelines.md`.
- **Light + Dark Theming:** `app/globals.css` defines paired `:root` (light) and `.dark` token sets; theme is initialized from the server-side `theme` cookie in `app/layout.tsx` and toggled via `components/layout/theme-toggle.tsx` (header) and Settings → Appearance. `--muted-foreground` darkened for WCAG AA; a `prefers-reduced-motion` block collapses animation.
- **Command Palette (⌘K):** `components/layout/command-palette.tsx` provides keyboard-driven wayfinding over the RBAC-filtered nav, triggered by the header search box and a global keydown listener in `app-shell.tsx`.
- **Section-Grouped Navigation:** Nav items now carry a `section` (`lib/types/nav.ts`: workspace → ai → observability → administration → developer), rendered with uppercase group headers and optional count badges by `components/layout/sidebar.tsx`. RBAC/feature filtering lives in `lib/nav/resolve-menu.ts`; empty sections are dropped and the `developer` (Components) entry is gated to non-production.
- **Functional Playground:** `/playground` now runs real one-shot completions against `POST /api/v1/chat` (agent + optional system prompt, SSE aggregated server-side with latency). Logic lives in `lib/actions/playground/`.
- **Settings Page:** New `/settings` route (`app/(authenticated)/settings/page.tsx`) with Profile / Appearance / API Keys / Notifications tabs.
- **Server-Side Pagination:** The Logs page moved to backend-driven pagination (`services/api/app/api/v1/logs.py` + `logs.service.ts`).
- **Usage Telemetry & Realistic Data:** Added the `chat_usage` container (per-turn model/tokens/latency/cost) with `usage_repository.py` + `usage_metrics.py`, backend routers for `analytics.py` / `logs.py` / `models.py` / `users.py`, a dedicated `user_directory` container with `user_repository.py`, and a `scripts/seed_dummy_data.py` seeder for a realistic Users/Analytics experience. Cross-partition usage queries and Cosmos `close()` lifecycle were hardened.

#### 2026-07-04 Updates

- **Folder-Structure Consolidation:** De-duplicated the BFF behind a single shared `proxyToBackend()` helper (`lib/bff/proxy.ts`); moved `components/dashboard/` → `components/layout/`, backend `app/chat/` → `app/domains/chat/`, and root `types/`/`hooks/`/`contexts/` under `lib/`. Infra reorganized into `infra/bicep/` + `infra/scripts/`. See `folder-structure.md` and AGENTS.md → "Where code lives (single-home rule)".
- **Backend Tool Split:** Tool implementations are grouped in the `chat/tools/` package (`calc`, `mermaid`, `misc`, `search`, `tables`). `tools/__init__.py` exports implementations and `chat/tool_registry.py` owns `TOOL_REGISTRY`.

#### 2026-04-28 Updates

- **File Search Provider Abstraction:** Replaced the monolithic `foundry_file_search.py` with a three-layer provider pattern. `file_search_base.py` defines the `FileSearchProvider` ABC and all shared persistence logic (Cosmos + in-memory). `file_search_foundry.py` contains `FoundryFileSearchProvider` as the concrete implementation. `file_search.py` is the public facade with a `get_file_search_provider()` factory, keeping callers (`thread_files.py`, `threads.py`, and `tools/search.py`) provider-agnostic. Adding a new vector store backend requires a new subclass and a factory branch.
- **Agent Showcase Welcome Screen:** The empty-thread welcome screen (`components/assistant-ui/thread.tsx`) now renders an `AgentShowcaseCard` grid (2 cols mobile / 3 cols sm+) for every available agent, with color-coded avatars, descriptions, and tool counts. Below the grid, `AgentStarterPrompts` displays three pre-built contextual prompts per agent that pre-fill the composer on click. Static prompt data is defined in `AGENT_PROMPTS` inside `thread.tsx`.
- **Agent Picker Promoted to Header:** The `AgentPicker` dropdown (`components/chat/agent-picker.tsx`) is now always visible in the chat header, replacing the previous static agent name + info popover. `AgentAvatar` is now exported for reuse.
- **Streaming Loading Indicators:** Ported `LoadingDots` + `AssistantRunningIndicator` from the GYS dashboard reference implementation. The running indicator shows three bouncing dots and a shimmer status line (`{agent} is thinking…` / `{agent} is running {toolName}…`) inside the assistant bubble while streaming, hidden once text begins flowing. CSS keyframes (`chat-dot-bounce`, `.chat-loading-dot`, cursor suppression) added to `app/globals.css`.

#### 2026-04-27 Updates

- **BFF via Route Handlers:** The BFF is implemented as Next.js Route Handlers under `app/api/v1/*` (each guards auth via `requireAuthenticatedUser` and forwards through `internalFetch`). A former root `proxy.ts` file was removed - it had the shape of Next.js middleware but was never wired (Next only auto-loads `middleware.ts`), so it was dead code; page/route protection lives in `app/(authenticated)/layout.tsx` and the route handlers.
- **Multi-Format Export Utilities:** Implemented comprehensive server-side utilities (`lib/export-utils.ts`) supporting Analytics data extraction into Excel, PDF, and consolidated CSV formats.
- **Multi-File Upload Component:** Upgraded the frontend `/example` route to support advanced multi-file drag-and-drop interactions.
- **Branding Enhancements:** Replaced text placeholders with the official GYS (Garuda Yamato Steel) logo in the login UI.
- **Chat UI Maturation:** Removed obsolete notification components and integrated a dynamic tool capabilities popover into the Chat Header to visually expose the active Agent's toolset.
- **Cosmos DB Integration:** Finalized the hybrid persistence model, adding the `sync_cosmos.py` idempotent bootstrapper and wiring FastAPI to auto-reconcile indexing policies on startup.

# Baseline Specification

Last updated: 2026-09-19

This document establishes the fundamental engineering baselines, quality standards, and feature expectations for the **MII Template Dashboard**. Any extensions or modifications to the repository should strictly adhere to these principles to maintain its enterprise-ready status.

## 1. Product Baseline

The application is fundamentally a full-stack, secure shell intended to host internal enterprise tools and AI-driven conversational interfaces.

- **Core Expectation:** The application must never feel like a simple "AI API Wrapper." It must provide a cohesive, branded dashboard experience featuring robust data visualization (e.g., Data Tables, Analytics) alongside its chat capabilities.
- **Availability:** Chat functionality must remain operational even in degraded states. If the persistent storage (Cosmos DB) is offline, the browser's local cache must seamlessly take over.

## 2. System & Integration Baseline

- **Frontend Environment:** Next.js 16 (App Router), React 19, TypeScript 6. Strict adherence to React Server Components (RSC) where applicable, keeping client bundles (`"use client"`) isolated to highly interactive leaves.
- **Backend Environment:** Python 3.11+, FastAPI, and Microsoft Agent Framework.
- **Transport Contract:** Browser calls reach FastAPI only through Next.js BFF Route Handlers (`app/api/v1/*`). Server Actions call FastAPI directly through server-only `internalFetch`; they must not loop through the browser-facing BFF.

## 3. Data & Security Baseline

- **Multi-Tenant Isolation:** Because a single Azure Cosmos DB instance may host multiple users, every request reaching the backend that reads or writes data must be scoped by an `X-User-Id` header injected by the trusted BFF proxy.
- **Credential Secrecy:** Secrets such as `COSMOS_DB_KEY` and Azure OpenAI Endpoints are strictly confined to the Python backend environment. The Next.js frontend only requires the `INTERNAL_API_URL`.
- **Session Management:** The template uses HMAC-signed, HTTP-only session cookies and optional Entra ID. `AUTH_SESSION_SECRET` is mandatory for a production frontend; development alone may use the deterministic process fallback.
- **Demo Security:** Demo sessions are explicitly marked in the signed payload. They may read all authenticated surfaces and perform only the allowlisted conversation writes (chat, thread upsert, message upsert). Central enforcement in `internalFetch` blocks agent CRUD, thread deletion, file upload, and other mutations; disabling `DEMO_LOGIN_ENABLED` invalidates issued demo cookies.

## 4. Quality & Linting Baseline

The project enforces strict automated checks to maintain codebase health:

- **Frontend:** TypeScript type-checking (`bun run typecheck`) and ESLint (`bun run lint`).
- **Backend:** Python linting and formatting via Ruff (`uv run ruff check .` and `uv run ruff format .`).
- **Domain Separation:** Business logic must not bleed into Next.js route handlers. Route handlers (`app/api/v1/*`) are for transport only; business mutations belong in `lib/actions/*`, and AI orchestration belongs in `services/api/app/*`.

## 5. Architectural Change Log

### 2026-09-19 Updates

- **Persistence Ownership:** The assistant-ui history adapter persists message rows through `POST /api/v1/threads/{thread_id}/messages`; FastAPI chat completion records telemetry only.
- **Demo Mutation Boundary:** Added one-click demo sessions with decode-time revocation and a centralized read-mostly mutation policy in `lib/demo/`.
- **Deployment Identity:** Bicep now uses separate Linux B2 frontend/backend plans and managed identity by default, including Cosmos/OpenAI RBAC and disabled Cosmos local auth.
- **Theme Initialization:** `app/layout.tsx` reads the server-side `theme` cookie and emits the initial `.dark` class; there is no inline pre-paint script.
- **Tool Registry Layout:** Tool implementations live in `app/domains/chat/tools/`, exports in `tools/__init__.py`, and bindings in `tool_registry.py`.

### 2026-07-08 Updates

- **Enterprise-Grade Redesign:** Rebuilt the dashboard onto a shared design system. New mandated building blocks: `components/ui/stat-card.tsx` (KPI tile), theme-aware Recharts wrappers under `components/charts/` (lazy-loaded via `charts/lazy.tsx`, each reading `--chart-*` tokens with `sr-only` data-table fallbacks), a named elevation scale (`shadow-elevation-1|2|3`), and `PageContainer`/`PageHeader` page rhythm. Home, Analytics, Models, Agents, and Users pages were rebuilt on these. See `brand-guidelines.md`.
- **Light + Dark Theming:** `app/globals.css` defines paired `:root` (light) and `.dark` token sets; theme is initialized from the server-side `theme` cookie in `app/layout.tsx` and toggled via `components/layout/theme-toggle.tsx` (header) and Settings → Appearance. `--muted-foreground` darkened for WCAG AA; a `prefers-reduced-motion` block collapses animation.
- **Command Palette (⌘K):** `components/layout/command-palette.tsx` provides keyboard-driven wayfinding over the RBAC-filtered nav, triggered by the header search box and a global keydown listener in `app-shell.tsx`.
- **Section-Grouped Navigation:** Nav items now carry a `section` (`lib/types/nav.ts`: workspace → ai → observability → administration → developer), rendered with uppercase group headers and optional count badges by `components/layout/sidebar.tsx`. RBAC/feature filtering lives in `lib/nav/resolve-menu.ts`; empty sections are dropped and the `developer` (Components) entry is gated to non-production.
- **Functional Playground:** `/playground` now runs real one-shot completions against `POST /api/v1/chat` (agent + optional system prompt, SSE aggregated server-side with latency). Logic lives in `lib/actions/playground/`.
- **Settings Page:** New `/settings` route (`app/(authenticated)/settings/page.tsx`) with Profile / Appearance / API Keys / Notifications tabs.
- **Server-Side Pagination:** The Logs page moved to backend-driven pagination (`services/api/app/api/v1/logs.py` + `logs.service.ts`).
- **Usage Telemetry & Realistic Data:** Added the `chat_usage` container (per-turn model/tokens/latency/cost) with `usage_repository.py` + `usage_metrics.py`, backend routers for `analytics.py` / `logs.py` / `models.py` / `users.py`, a dedicated `user_directory` container with `user_repository.py`, and a `scripts/seed_dummy_data.py` seeder for a realistic Users/Analytics experience. Cross-partition usage queries and Cosmos `close()` lifecycle were hardened.

### 2026-07-04 Updates

- **Folder-Structure Consolidation:** De-duplicated the BFF behind a single shared `proxyToBackend()` helper (`lib/bff/proxy.ts`); moved `components/dashboard/` → `components/layout/`, backend `app/chat/` → `app/domains/chat/`, and root `types/`/`hooks/`/`contexts/` under `lib/`. Infra reorganized into `infra/bicep/` + `infra/scripts/`. See `folder-structure.md` and AGENTS.md → "Where code lives (single-home rule)".
- **Backend Tool Split:** Tool implementations are grouped in the `chat/tools/` package (`calc`, `mermaid`, `misc`, `search`, `tables`). `tools/__init__.py` exports implementations and `chat/tool_registry.py` owns `TOOL_REGISTRY`.

### 2026-04-28 Updates

- **File Search Provider Abstraction:** Replaced the monolithic `foundry_file_search.py` with a three-layer provider pattern. `file_search_base.py` defines the `FileSearchProvider` ABC and all shared persistence logic (Cosmos + in-memory). `file_search_foundry.py` contains `FoundryFileSearchProvider` as the concrete implementation. `file_search.py` is the public facade with a `get_file_search_provider()` factory, keeping callers (`thread_files.py`, `threads.py`, and `tools/search.py`) provider-agnostic. Adding a new vector store backend requires a new subclass and a factory branch.
- **Agent Showcase Welcome Screen:** The empty-thread welcome screen (`components/assistant-ui/thread.tsx`) now renders an `AgentShowcaseCard` grid (2 cols mobile / 3 cols sm+) for every available agent, with color-coded avatars, descriptions, and tool counts. Below the grid, `AgentStarterPrompts` displays three pre-built contextual prompts per agent that pre-fill the composer on click. Static prompt data is defined in `AGENT_PROMPTS` inside `thread.tsx`.
- **Agent Picker Promoted to Header:** The `AgentPicker` dropdown (`components/chat/agent-picker.tsx`) is now always visible in the chat header, replacing the previous static agent name + info popover. `AgentAvatar` is now exported for reuse.
- **Streaming Loading Indicators:** Ported `LoadingDots` + `AssistantRunningIndicator` from the GYS dashboard reference implementation. The running indicator shows three bouncing dots and a shimmer status line (`{agent} is thinking…` / `{agent} is running {toolName}…`) inside the assistant bubble while streaming, hidden once text begins flowing. CSS keyframes (`chat-dot-bounce`, `.chat-loading-dot`, cursor suppression) added to `app/globals.css`.

### 2026-04-27 Updates

- **BFF via Route Handlers:** The BFF is implemented as Next.js Route Handlers under `app/api/v1/*` (each guards auth via `requireAuthenticatedUser` and forwards through `internalFetch`). A former root `proxy.ts` file was removed — it had the shape of Next.js middleware but was never wired (Next only auto-loads `middleware.ts`), so it was dead code; page/route protection lives in `app/(authenticated)/layout.tsx` and the route handlers.
- **Multi-Format Export Utilities:** Implemented comprehensive server-side utilities (`lib/export-utils.ts`) supporting Analytics data extraction into Excel, PDF, and consolidated CSV formats.
- **Multi-File Upload Component:** Upgraded the frontend `/example` route to support advanced multi-file drag-and-drop interactions.
- **Branding Enhancements:** Replaced text placeholders with the official GYS (Garuda Yamato Steel) logo in the login UI.
- **Chat UI Maturation:** Removed obsolete notification components and integrated a dynamic tool capabilities popover into the Chat Header to visually expose the active Agent's toolset.
- **Cosmos DB Integration:** Finalized the hybrid persistence model, adding the `sync_cosmos.py` idempotent bootstrapper and wiring FastAPI to auto-reconcile indexing policies on startup.

# CLAUDE.md: JagaRupa

See AGENTS.md first (JagaRupa rules take precedence over the inherited template notes below).

## Inherited template notes

Assistant context and playbook for working on this repository.

## Project Summary

**MII Template Dashboard** is a production-ready, full-stack boilerplate designed for building scalable, authenticated AI applications. It emphasizes a strict frontend/backend separation optimized for enterprise environments.

### Core Architecture

1. **Frontend**: Next.js 16 App Router + React 19 + Tailwind CSS v4 + Radix UI + `assistant-ui`.
2. **Proxy Layer**: A Next.js Backend-for-Frontend (BFF) implemented as Route Handlers under `app/api/v1/*` (each forwards to FastAPI via `lib/api-client/internalFetch`), ensuring the browser never communicates directly with the Python backend.
3. **Backend**: FastAPI (Python 3.11+) handling business logic, utilizing the Microsoft Agent Framework to orchestrate multi-agent YAML workflows across providers like Azure OpenAI and Foundry.
4. **Data & Persistence**: A robust hybrid approach combining local-first immediate UX (`localStorage`) with server-side synchronization (Azure Cosmos DB).

### Key Capabilities

- **Streaming Multi-Agent Chat**: Seamless switching between YAML-defined agents, dynamic tool execution, multimodal attachments, and thread file search.
- **Functional Playground**: `/playground` runs one-shot completions against `POST /api/v1/chat` (agent + optional system prompt, SSE aggregated server-side). See `lib/actions/playground/`.
- **Operational Dashboards**: Home, Analytics, Models, Users, and Logs pages backed by per-turn usage telemetry (`chat_usage` container) with server-side pagination.
- **Data Analytics & Export**: Built-in utilities (`lib/export-utils.ts`) for multi-format data export (Excel, PDF, CSV) and complex data tables.
- **Enterprise Design System**: Light + dark themes, ⌘K command palette, KPI `StatCard` tiles, theme-aware Recharts wrappers (`components/charts/`), pure flat surfaces (no shadows or backdrop blur; solid fills + 1px borders, overlays use `border-border-strong`, modal backdrops `bg-scrim`, outline-based `focus-ring`), and section-grouped navigation. Fluent 2 design language (Microsoft 365 admin center / Azure portal look): MII blue `#037EC5` as brand on Fluent neutral surfaces, MII green `#72BE46` for success only, no gradients or glows. Segoe UI Variable system stack (UI) + Cascadia Code / Consolas / Geist Mono (code, IDs, metrics). See `.agent/docs/brand-guidelines.md`.
- **Auth & Security**: Protected BFF routes with signed session cookies (plus optional Entra ID OAuth2) and secure header-based identity propagation to the backend.
- **Demo Access**: `DEMO_LOGIN_ENABLED` is enabled unless explicitly set to `false` or `0`. Demo sessions carry `demo: true`, use the fixed `user:demo` identity and admin navigation role, and are read-only except for chat, thread creation/sync, and message sync.

## Flow & Guardrails

```text
Browser -> Next.js UI -> Next.js Proxy (BFF) -> FastAPI -> Cosmos DB / AI Provider
```

1. **Browser never calls FastAPI directly.** Always route through the BFF (`app/api/v1/*`) or a Server Action.
2. **Keep BFF routes thin.** Transport/proxy only — use the shared `proxyToBackend()` helper in `lib/bff/`.
3. **Keep business logic in Vertical Slices:** `lib/actions/*` for Next.js Server Actions and `services/api/app/*` for FastAPI domains.
4. **Data path:** Server Actions are the default for internal page data; use a BFF route only when a URL is required (streaming, OAuth, `fetch()`-based adapters). See AGENTS.md → "Data access convention".
5. **Single-home rule:** one category → one home. Shared types in `lib/types/`, hooks in `lib/hooks/`, design-system primitives in `components/ui/` (no app imports). No root-level `types/`, `hooks/`, or `contexts/`.
6. **Do not move backend credentials to client code.**
7. **Demo writes are centrally guarded.** All FastAPI calls, including Server Actions, pass through `lib/api-client/internal-fetch.ts`. Demo sessions may read broadly and may only `POST` chat, thread metadata, and thread messages; other mutations fail with 403. Mutation routes also enforce same-origin requests where applicable.
8. **Always update documentation.** Keep `.agent/docs/*` aligned with any architectural changes.

## Important Paths

- **Chat UI Shell**: `components/chat/chat-shell.tsx`
- **BFF Route Handlers**: `app/api/v1/*/route.ts` (auth guarded by `app/(authenticated)/layout.tsx` + `lib/auth/require-auth.ts`)
- **Client Sync**: `lib/chat/chat-threads-context.tsx`, `lib/chat/thread-history-adapter.ts`, `lib/chat/sync-outbox.ts`
- **Demo Auth**: `app/api/v1/auth/demo/route.ts`, `lib/demo/demo.config.ts`, `lib/demo/demo.ts`
- **Session Repository**: `lib/actions/auth/auth.repository.ts`
- **Backend Chat Router**: `services/api/app/domains/chat/router.py`
- **Backend Thread Router**: `services/api/app/api/v1/threads.py`
- **Backend Thread File Router**: `services/api/app/api/v1/thread_files.py`
- **Backend Bootstrapper**: `services/api/scripts/sync_cosmos.py`
- **Dummy-Data Seeder**: `services/api/scripts/seed_dummy_data.py`
- **Usage Telemetry**: `services/api/app/repositories/usage_repository.py`, `services/api/app/services/usage_metrics.py`
- **Observability Routers**: `services/api/app/api/v1/{analytics,logs,models,users}.py`
- **Design System**: `components/ui/stat-card.tsx`, `components/charts/`, `components/layout/command-palette.tsx`, `components/layout/theme-toggle.tsx`

## Commands

**Frontend:**

```bash
bun install
bun run dev
bun run typecheck
bun run lint
bun run test:e2e     # Playwright smoke suite (builds + runs on port 3100)
```

The smoke suite needs no credentials: it starts its own FastAPI with
`SKIP_DATABASE=true` and stubs the AI provider by intercepting `/api/v1/chat`.
It runs against the production build, not `bun run dev`.

**Backend:**

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check app
uv run python -m scripts.sync_cosmos --dry-run
uv run python -m scripts.seed_dummy_data   # seed realistic users + usage telemetry
```

## Environment Configuration

**Frontend:**

- `INTERNAL_API_URL` (Points to FastAPI host)
- `AUTH_SESSION_SECRET` (required in production; signs `template_session`)
- `DEMO_LOGIN_ENABLED` (default-on; set `false` or `0` to hide/disable demo login and invalidate demo cookies)
- `NEXT_PUBLIC_APP_URL`
- `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI` (optional Microsoft login)

**Backend:**

- `DEFAULT_PROVIDER` + credentials (e.g., Azure OpenAI keys)
- `COSMOS_DB_URL`, `COSMOS_DB_KEY`, `COSMOS_CHAT_CONTAINER`, `COSMOS_THREADS_CONTAINER`, `COSMOS_THREAD_FILES_CONTAINER`, `COSMOS_AGENTS_CONTAINER`, `COSMOS_USAGE_CONTAINER`, `COSMOS_USERS_CONTAINER`
- `SKIP_DATABASE` (Set to `true` to force local-only mode)
- `FILE_SEARCH_ENABLED`
- `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`
- `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME`
- `AZURE_AI_FOUNDRY_API_KEY` (or managed identity mode)

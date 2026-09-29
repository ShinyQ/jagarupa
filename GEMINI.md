# GEMINI.md — MII Template Dashboard

Assistant context and playbook for working on this repository.

## Project Overview

**MII Template Dashboard** is an enterprise-grade full-stack boilerplate for AI applications. It leverages a rigorous frontend-backend separation to keep prompts, credentials, and complex orchestration secure on the server while delivering a highly interactive client experience.

### Layered Architecture

1. **Frontend (Next.js 16 App Router)**: UI built with React 19, Tailwind CSS v4, and `assistant-ui`.
2. **BFF Proxy Layer (`app/api/v1/*` Route Handlers)**: Route all frontend API calls securely to the backend, appending required session headers.
3. **Backend (FastAPI & Agent Framework)**: Manages AI orchestration, tool execution, and dynamic YAML-based multi-agent routing.
4. **Hybrid Persistence**: Combines `localStorage` for immediate zero-latency chat UX with Azure Cosmos DB for permanent cross-session synchronization.

### Standout Features

- **Multi-Agent Chat**: Streaming responses, dynamic tool registries, multimodal uploads, thread file search, and markdown/mermaid rendering.
- **Analytics & File Handling**: Multi-format data exports (Excel, PDF, CSV) via `lib/export-utils.ts` and robust multi-file upload components.
- **Secure Authentication**: Protected Next.js server actions and API routes with signed cookies, ensuring identity is propagated securely via headers (`X-User-Id`).
- **Brand & Type**: Fluent 2 design language (Microsoft 365 admin center / Azure portal look). MII blue `#037EC5` (brand-500) on pure flat Fluent neutral surfaces (no shadows or backdrop blur; solid fills + 1px borders, overlays `border-border-strong`, modal backdrops `bg-scrim`), green `#72BE46` (brand-green-500) for success only; Segoe UI Variable system stack (UI) + Cascadia Code / Consolas / Geist Mono (code, IDs, metrics; Geist Mono via `next/font/google`). See `.agent/docs/brand-guidelines.md`.
- **Controlled Demo Flow**: Demo Login creates a fixed `user:demo` session marked `demo: true` with an admin navigation role. `internalFetch` permits broad reads and only chat/thread creation/message-sync writes; all other demo mutations return 403.

## Core Request Flow

```text
Browser -> Next.js UI -> Next.js Proxy (BFF) -> FastAPI -> Cosmos DB / AI Provider
```

- **Rule 1**: The Next.js BFF must remain thin; no heavy business logic should reside in route handlers.
- **Rule 2**: Server actions must be strictly typed and structured within vertical slices (`lib/actions/{domain}`).
- **Rule 3**: Backend must fail gracefully if Cosmos DB is unreachable, allowing the frontend to fall back to `localStorage`.
- **Rule 4**: Keep demo enforcement centralized in `lib/api-client/internal-fetch.ts` and the allowlist in `lib/demo/demo.config.ts`; do not bypass it with direct backend calls.

## Directory Anchors

- `app/api/v1/` — Next.js BFF routes
- `lib/chat/` — Local cache, contexts, and history adapters
- `lib/demo/` — Demo feature flag, identity constants, and mutation allowlist
- `lib/actions/auth/auth.repository.ts` — Signed email, Entra, and demo sessions
- `lib/export-utils.ts` — Utilities for PDF/Excel/CSV exports
- `services/api/app/domains/chat/` — Python streaming chat runtime and agent registry
- `services/api/app/api/v1/threads.py` — Python Cosmos DB persistence endpoints
- `services/api/app/api/v1/thread_files.py` — Python thread file upload/list/delete endpoints
- `.agent/docs/` — Project architecture and reference documentation

## Development Commands

**Frontend:**

```bash
bun install
bun run dev
bun run typecheck
bun run lint
```

**Backend:**

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check app
uv run python -m scripts.sync_cosmos --dry-run
```

## Environment Essentials

**Frontend:**

- `INTERNAL_API_URL`
- `AUTH_SESSION_SECRET` (required in production)
- `DEMO_LOGIN_ENABLED` (enabled unless set to `false` or `0`)
- `NEXT_PUBLIC_APP_URL`
- `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI` (optional)

**Backend Cosmos Variables:**

- `COSMOS_DB_URL`
- `COSMOS_DB_PRIMARY_KEY` (or `COSMOS_DB_KEY`)
- `COSMOS_DB_DATABASE_NAME` (or `COSMOS_DB_DATABASE`)
- `COSMOS_DB_CONTAINER_NAME` (or `COSMOS_CHAT_CONTAINER`)
- `COSMOS_THREADS_CONTAINER`
- `COSMOS_THREAD_FILES_CONTAINER`
- `PARTITION_KEY_PATH`
- `SKIP_DATABASE` (Set to `true` to run strictly local-first without DB errors)
- `FILE_SEARCH_ENABLED`
- `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`
- `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME`
- `AZURE_AI_FOUNDRY_API_KEY` (or managed identity mode)

FastAPI startup automatically executes a best-effort bootstrap to create missing DB resources when Cosmos is configured.

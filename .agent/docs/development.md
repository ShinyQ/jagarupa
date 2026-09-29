# Development Guide

Last updated: 2026-09-19

This document provides a comprehensive guide to setting up, running, and debugging the MII Template Dashboard in a local environment.

## 1. System Prerequisites

Before beginning, ensure your local machine has the following modern toolchain installed:

- **Bun (1.3+)**: The ultra-fast JavaScript runtime and package manager used for the Next.js frontend.
- **Python (3.11+)**: The language requirement for the FastAPI backend.
- **uv**: The lightning-fast Python package installer and virtual environment manager (replaces `pip` and `venv`).

## 2. Frontend Setup (Next.js)

The frontend acts as the visual shell and proxy. It can be run independently for UI development, though chat features will fail until the backend is active.

```bash
# 1. Install all Node modules using Bun
bun install

# 2. Duplicate the environment template
cp .env.example .env.local

# 3. Start the Next.js development server
bun run dev
```

The application will be available at `http://localhost:3000`.
_Note: Ensure `INTERNAL_API_URL=http://127.0.0.1:8000` is set in `.env.local` so the Next.js proxy knows where to route backend requests._

Also configure `AUTH_SESSION_SECRET` for stable signed sessions (mandatory when
`NODE_ENV=production`). `DEMO_LOGIN_ENABLED` defaults to enabled; set it to
`false` to hide the demo login and invalidate existing demo cookies.

## 3. Backend Setup (FastAPI)

The backend handles AI orchestration, agent tool execution, and database synchronization.

```bash
# 1. Navigate to the backend directory
cd services/api

# 2. Sync dependencies using uv (creates a virtual environment automatically)
uv sync

# 3. Duplicate the environment template
cp .env.example .env

# 4. Start the FastAPI server with hot-reloading
uv run uvicorn main:app --reload --port 8000
```

The backend API will be available at `http://127.0.0.1:8000`. You can view the automatically generated Swagger UI at `http://127.0.0.1:8000/docs`.

## 4. Azure Cosmos DB Local Configuration

The template supports a "Local-First" fallback mode. If you do not have an Azure Cosmos DB instance provisioned yet, simply set the following in `services/api/.env`:
`SKIP_DATABASE=true`
Thread/history persistence and Cosmos-backed dashboards will be unavailable, so
the frontend falls back to `localStorage` for chat history. Real chat still
requires a configured AI provider; `SKIP_DATABASE` does not stub model calls.

**When you are ready to connect a real database:**

1. Populate `COSMOS_DB_URL` and `COSMOS_DB_PRIMARY_KEY` in `services/api/.env`.
2. Set `SKIP_DATABASE=false`.
3. (Optional for thread document search) configure:
   - `FILE_SEARCH_ENABLED=true`
   - `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`
   - `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME`
   - `AZURE_AI_FOUNDRY_API_KEY` (or managed identity mode)
4. The FastAPI app will automatically attempt a "best-effort" bootstrap on startup to create the necessary databases and containers.
5. Alternatively, you can run the idempotent bootstrapper manually to reconcile indexing policies:
   ```bash
   cd services/api
   uv run python -m scripts.sync_cosmos
   uv run python -m scripts.sync_cosmos --dry-run
   ```
6. (Optional) Seed realistic demo data so the Users / Analytics / Models / Logs dashboards render
   meaningfully out of the box:
   ```bash
   cd services/api
   uv run python -m scripts.seed_dummy_data
   ```

## 5. End-to-End Smoke Suite

Run the Playwright suite from the repository root:

```bash
bun run test:e2e
```

`playwright.config.ts` builds and starts the **production** Next.js frontend,
using port `3100` by default (`E2E_PORT` overrides it), and starts FastAPI with
`SKIP_DATABASE=true`. No Cosmos credentials are required. `e2e/chat.spec.ts`
intercepts `/api/v1/chat` with a canned SSE response, so the suite exercises the
assistant-ui stream parser without calling an AI provider.

## 6. Daily Development Commands

**Frontend Quality Assurance:**

- `bun run typecheck`: Enforces strict TypeScript compliance across all components and server actions.
- `bun run lint`: Runs ESLint to catch anti-patterns.
- `bun run format`: Runs Prettier across the codebase.

**Backend Quality Assurance:**

- `UV_CACHE_DIR=/tmp/uv-cache uv run ruff check .`: Runs Ruff while keeping cache sandbox-safe.
- `uv run ruff format .`: Formats the Python codebase to standard PEP-8 style guidelines.

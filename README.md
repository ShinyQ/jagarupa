# JagaRupa

Agentic, on-brand campaign image studio for Indonesian UMKM sellers, built on Microsoft Foundry for the Microsoft Agentic AI Hackathon. Banking / enterprise scope was removed on 2026-09-30 (constitution v2.0.0).

> **Status (2026-09-30):** repository bootstrapped from the MII Template Dashboard. Features are being specified with GitHub Spec Kit (`specs/NNN-*`). Template modules not needed by JagaRupa are removed in feature `001-platform-foundation`.

| Start here | |
|---|---|
| Research synthesis | [docs/research/99-synthesis.md](docs/research/99-synthesis.md) |
| Flow diagrams | [docs/architecture/overall-flow.md](docs/architecture/overall-flow.md) |
| Deployment (source of truth for names, regions, models) | [docs/deployment/00-conventions.md](docs/deployment/00-conventions.md) |
| Spec Kit constitution | [.specify/memory/constitution.md](.specify/memory/constitution.md) |
| Feature specs | `specs/` |

Azure: subscription `IUR-AI-ML-9K`, resource group `RG-RnD-JagaRupa` (Indonesia Central for app and data; East US 2, East US and Sweden Central for AI services).

---

## Template baseline (inherited, being adapted)


A production-ready template for building authenticated AI dashboards with a Next.js frontend, a FastAPI backend, and a Backend-for-Frontend (BFF) layer between them.

The frontend provides the dashboard shell, auth-gated routes, data views, and chat UI. The backend hosts versioned APIs, agent definitions, provider integrations, and streaming chat behavior.

> Quick start: `bun install && bun run dev`

---

## What This Template Includes

- Next.js 16 App Router frontend with authenticated and public route groups
- A BFF layer under `app/api/v1/*` so backend URLs and credentials stay server-side
- FastAPI service in `services/api/` for health, sample data, chat, agent discovery, capabilities, and usage observability
- Streaming AI chat with agent selection, runtime agent CRUD, and a functional Playground
- Optional multimodal attachments enforced by backend MIME and size limits
- Fluent 2 enterprise design system (Microsoft 365 admin center look): light + dark themes, ⌘K command palette, KPI stat cards, theme-aware charts, and section-grouped navigation
- Operational dashboards (Home, Analytics, Models, Users, Logs) backed by per-turn usage telemetry with server-side pagination
- Reusable UI primitives, dashboard layout components, and feature scaffolding

---

## Tech Stack

| Layer            | Technology                                                                          |
| :--------------- | :---------------------------------------------------------------------------------- |
| Frontend         | Next.js 16, React 19, TypeScript 6                                                  |
| Styling          | Tailwind CSS 4, Fluent 2 tokens, Segoe UI Variable + Cascadia Code (MII blue brand) |
| UI primitives    | Radix UI                                                                            |
| Frontend runtime | Bun 1.3+                                                                            |
| Backend          | FastAPI, Python 3.11+                                                               |
| Python tooling   | uv, ruff                                                                            |
| AI backend       | Agent Framework SDK with OpenAI, Azure, Anthropic, Bedrock support                  |

---

## Prerequisites

- Bun 1.3+
- Python 3.11+
- uv

---

## Frontend Setup

1. Copy the environment file.
2. Install dependencies.
3. Start the Next.js dev server.

```bash
cp .env.example .env.local
bun install
bun run dev
```

Open http://localhost:3000.

- `/` redirects to `/home`
- Authenticated routes redirect to `/login` if there is no session
- The login screen posts to the local BFF route at `/api/v1/auth/login`

If you only want to work on layout and UI, the frontend can run without the Python service, but backend-backed routes will fail until `INTERNAL_API_URL` is reachable.

---

## Backend Setup

From the repository root:

```bash
cd services/api
uv sync
cp .env.example .env
uv run uvicorn main:app --reload --port 8000
```

Then make sure your frontend `.env.local` points at the backend:

```bash
INTERNAL_API_URL=http://127.0.0.1:8000
```

The FastAPI app exposes docs in development at:

- http://127.0.0.1:8000/docs
- http://127.0.0.1:8000/redoc

---

## Environment Variables

### Frontend `.env.local`

```bash
NEXT_PUBLIC_APP_NAME="AI-ME Dashboard"
NEXT_PUBLIC_APP_URL=http://localhost:3000
NODE_ENV=development
PORT=3000
INTERNAL_API_URL=http://127.0.0.1:8000
AUTH_SESSION_SECRET=replace-with-a-long-random-value
DEMO_LOGIN_ENABLED=true
PASSWORD_LOGIN_ENABLED=true
```

The frontend does not need direct AI provider credentials. Those stay in the FastAPI service.

### Demo login

Demo Login is enabled by default; set `DEMO_LOGIN_ENABLED=false` (or `0`) to hide the button, reject the demo endpoint, and invalidate existing demo-marked sessions. The fixed demo identity can browse every authenticated page, including admin navigation, but is read-only except for chat completion, thread creation/metadata sync, and message-history sync. All other mutations return 403.

### Password login (dev and hackathon)

Seeded accounts `seller@jagarupa.dev` (owner of Bu Sari, `t-umkm-busari`, full non-demo rights) and `ops@jagarupa.dev` (platform operator) sign in with email + password when `PASSWORD_LOGIN_ENABLED` is on (default on in local development, `false` for pilot). Seed them with `cd services/api && uv run python -m scripts.seed_password_users`; passwords are in Key Vault (`az keyvault secret show --vault-name <kv-jr-dev-*> -n seed-password-seller --query value -o tsv`). Local run against `dev`: [runbook Part E](docs/deployment/05-deployment-runbook.md#part-e-password-login-and-local-run-against-dev).

### Backend `services/api/.env`

Key settings:

- `DEFAULT_PROVIDER` selects the provider backend
- `DEFAULT_MODEL` selects the default model name
- `MODEL_REASONING_EFFORT` sets the reasoning effort for reasoning deployments such as `gpt-6-luna` / `gpt-6-sol` (leave unset for `model-router`)
- `AGENTS_DIR` points to YAML agent definitions
- `DEFAULT_AGENT` sets the fallback agent
- `MULTIMODAL_ENABLED` toggles image/file support
- `MAX_ATTACHMENT_SIZE_MB` and `ALLOWED_MIME_TYPES` enforce attachment policy

Supported provider modes in the backend template:

- `azure-foundry`
- `azure-openai`
- `openai`
- `anthropic`
- `bedrock`

---

## Common Commands

### Frontend

| Command                | Description                                 |
| :--------------------- | :------------------------------------------ |
| `bun run dev`          | Start the Next.js dev server                |
| `bun run build`        | Build for production                        |
| `bun run start`        | Start the production server                 |
| `bun run lint`         | Run ESLint                                  |
| `bun run typecheck`    | Run TypeScript checks                       |
| `bun run format`       | Format the repository with Prettier         |
| `bun run format:check` | Check formatting                            |
| `bun run test:e2e`     | Run production-build Playwright smoke tests |

### Backend

| Command                                        | Description                  |
| :--------------------------------------------- | :--------------------------- |
| `uv sync`                                      | Install backend dependencies |
| `uv run uvicorn main:app --reload --port 8000` | Start FastAPI locally        |
| `uv run ruff check .`                          | Run Python linting           |
| `uv run ruff format .`                         | Format Python code           |

Note: this repository intentionally uses `NODE_ENV=production next build` for builds. Avoid switching the build script to `bun --bun next build`; that path is known to fail in this repo during prerender.

Playwright builds and starts the production frontend on port `3100` by default (`E2E_PORT` can override it), starts FastAPI with `SKIP_DATABASE=true`, and stubs `/api/v1/chat` with a canned SSE response. This validates the browser integration without Cosmos or live AI-provider credentials.

---

## API Surface

### FastAPI

| Endpoint                         | Description                                     |
| :------------------------------- | :---------------------------------------------- |
| `GET /health`                    | Service health probe                            |
| `GET /api/v1/hello`              | Sample JSON envelope                            |
| `GET /api/v1/items`              | Paginated sample items                          |
| `POST /api/v1/chat`              | Streaming AI chat endpoint                      |
| `GET /api/v1/agents`             | Active agents from the runtime registry         |
| `GET /api/v1/capabilities`       | Runtime capabilities such as multimodal support |
| `/api/v1/admin/agents`           | Runtime agent CRUD (list/create/update/delete)  |
| `GET /api/v1/threads[/…]`        | Thread metadata, message history, and files     |
| `GET /api/v1/analytics/overview` | Aggregated call, latency, error, and cost KPIs  |
| `GET /api/v1/analytics/models`   | Usage, token, and cost rollups by model         |
| `GET /api/v1/logs`               | Server-side paginated per-turn usage logs       |
| `GET /api/v1/models`             | Per-model usage rollups                         |
| `GET /api/v1/users`              | Users directory (paginated)                     |

### Next.js BFF

The frontend proxies backend requests through `app/api/v1/*` routes. This keeps internal backend URLs and future auth/session logic out of the browser.

---

## Project Structure

```text
AI-ME-Template-Dashboard/
├── app/
│   ├── (authenticated)/   # Dashboard pages behind session checks
│   ├── (public)/          # Public routes such as login
│   └── api/v1/            # BFF routes for frontend-to-backend communication
├── components/
│   ├── assistant-ui/      # Chat rendering, markdown, attachments, streaming helpers
│   ├── chat/              # Chat shell and thread UI
│   ├── layout/            # App shell: navbar, sidebar, page containers
│   ├── data/              # Table shell and pagination helpers
│   ├── feedback/          # Progress and status components
│   └── ui/                # Design-system primitives (no app/feature imports)
├── lib/
│   ├── actions/           # Server-action vertical slices (per-domain business logic)
│   ├── api-client/        # Server-side backend client (internalFetch)
│   ├── auth/              # Session and auth helpers
│   ├── bff/               # Shared BFF proxy helper (proxyToBackend)
│   ├── chat/              # Chat-related utilities + contexts
│   ├── config/            # Environment and runtime config
│   ├── hooks/             # Shared React hooks
│   ├── nav/               # Navigation definitions
│   ├── types/             # Shared TypeScript types
│   └── dashboard-context.tsx  # App-shell context provider
├── services/api/          # FastAPI application and agent definitions
│   └── app/
│       ├── api/v1/        # HTTP routers (layered domains)
│       ├── domains/       # Self-contained vertical domains (e.g. chat)
│       ├── services/      # Shared/cross-cutting application services
│       ├── repositories/  # Data access
│       ├── core/ · db/ · schemas/
└── infra/
    ├── bicep/             # IaC templates (main + modules)
    └── scripts/           # Provision + deploy scripts
```

---

## Architecture

```text
Browser -> Next.js UI -> app/api/v1 BFF ─┐
Next.js RSC/Server Actions ──────────────┴-> internalFetch -> FastAPI -> AI provider
```

Browser-addressable requests such as chat streaming use the BFF. Page-oriented reads and mutations use Server Actions, which call FastAPI directly through the same server-only `internalFetch` transport. This separation keeps provider credentials and backend-only logic on the server while the frontend focuses on rendering, session-aware routing, and client interaction.

---

## Deployment

Infrastructure is provisioned with Bicep (`infra/bicep/`, see `.agent/docs/azure-deployment.md`). Code ships two ways:

- **CD (default):** `.github/workflows/cd.yml` deploys on every push to `main` (only the side that changed: `services/api/**` for the backend, everything else except docs for the frontend) or manually via `workflow_dispatch` (`all` / `frontend` / `backend`). It authenticates with the publish-profile secrets `AZURE_WEBAPP_PUBLISH_PROFILE_FRONTEND` / `AZURE_WEBAPP_PUBLISH_PROFILE_BACKEND`, then health-checks `/login` and `/health`. The header of `cd.yml` documents how to rotate the profiles.
- **Manual:** `./infra/scripts/deploy-frontend.sh` and `./infra/scripts/deploy-backend.sh` (same packaging, via `az webapp deploy`).

---

## Documentation

Additional implementation docs live under `.agent/docs/`.

Useful entry points:

- `.agent/docs/baseline.md`
- `.agent/docs/overview.md`
- `.agent/docs/architecture.md`
- `.agent/docs/backend.md`
- `.agent/docs/development.md`
- `.agent/docs/agents-and-tools.md`
- `.agent/docs/ai-integration.md`

---

## Extending The Template

1. Add a new dashboard route under `app/(authenticated)/`
2. Add or update BFF handlers under `app/api/v1/`
3. Add backend endpoints in `services/api/app/`
4. Update `services/api/agents/default.yaml`, or create non-default agents through the runtime admin API when Cosmos is enabled
5. Replace the demo auth flow with your real identity provider and session model

---

## License

No license is declared in this repository. Add one that matches your intended usage.

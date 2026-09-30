# AGENTS.md: JagaRupa

**Read first:** this repo is JagaRupa, seeded from the MII Template Dashboard. The template playbook below still describes the inherited code; JagaRupa-specific rules take precedence:

- Spec-driven: every feature goes through GitHub Spec Kit (`/speckit.*` in `.github/agents` and `.github/prompts`); follow `.specify/memory/constitution.md` and the active `specs/NNN-*/` artifacts.
- Names, regions, models, env vars: `docs/deployment/00-conventions.md` is the source of truth (prefix `jr`, RG `RG-RnD-JagaRupa`).
- Scope: UMKM sellers only; banking / enterprise tier is hard-removed (constitution v2.0.0). Where research docs mention banks, OJK or tiers, the constitution wins.
- Product and design decisions: `docs/research/99-synthesis.md`; flows: `docs/architecture/overall-flow.md`.
- Never use em dashes in code, comments, docs, commits or UI copy.
- Prefer the `rtk` wrapper for git.

---

## Inherited template playbook

Agent assistant playbook for working on this repository.

## Project Overview

**MII Template Dashboard** is a production-ready, full-stack boilerplate for building scalable, authenticated AI applications with enterprise-grade security. It uses a strict frontend/backend separation enforced by a Backend-for-Frontend (BFF) proxy.

- **Brand:** MII (Mitra Integrasi Informatika): primary color `#037EC5` (brand-500), MII green `#72BE46` (brand-green-500) reserved for success/positive states. **Fluent 2** design language (Microsoft 365 admin center / Azure portal look): **pure flat** neutral surfaces (no shadows or blur; solid fills and 1px borders only), 4px control and 8px card radii, Fluent type ramp. Fonts: Segoe UI Variable system stack (UI) + Cascadia Code / Consolas / Geist Mono (code, IDs, metrics).
- **Purpose:** Multi-agent streaming chat with tool calling, thread persistence, file search, analytics export, and role-based access — ready to clone and customise.

## Architecture

```
Browser  →  Next.js UI  →  Next.js BFF (app/api/v1/*)  →  FastAPI  →  Cosmos DB / AI Provider
```

Three tiers:

1. **Presentation (Browser + Next.js App Router)** — React 19, Tailwind CSS v4, Radix UI, `assistant-ui`.
2. **Proxy / BFF (Next.js `app/api/v1/*`)** — validates the session cookie, injects `X-User-Id` / `X-User-Email` headers, forwards to FastAPI. The browser **never** calls FastAPI directly.
3. **Business Logic (FastAPI + Microsoft Agent Framework)** — streaming chat, multi-agent orchestration, Cosmos DB sync, file search.

Azure deployment uses separate Linux B2 App Service plans for frontend and backend so they can scale independently. The backend uses its system-assigned managed identity for Cosmos DB and Azure OpenAI by default; key auth is an explicit `useManagedIdentity=false` fallback.

### Guardrails

1. Browser never calls FastAPI directly — always route through the BFF (`app/api/v1/*`) or a Server Action.
2. Keep BFF routes thin — transport/proxy only, no business logic. Use the shared `proxyToBackend()` helper (`lib/bff/`).
3. Keep business logic in vertical slices: `lib/actions/*` (Next.js Server Actions) and `services/api/app/*` (FastAPI domains).
4. Do not move backend credentials to client code.

### Data access convention (BFF route vs Server Action)

Both reach FastAPI through `internalFetch`. Pick by **how the browser consumes the data**, not by feature:

- **Server Action (default)** — internal page reads + mutations consumed by RSC/forms. Type-safe end
  to end, no route boilerplate. Lives in `lib/actions/<domain>/`. Used by: users, logs, models,
  analytics, playground.
- **BFF Route Handler** — only when a **URL is required**: SSE/streaming (`chat`, `jobs/[id]/stream`),
  OAuth callbacks, adapters that must `fetch()` a URL (e.g. `assistant-ui`), or any future
  external/mobile consumer. Lives in `app/api/v1/<resource>/route.ts`.

When unsure, default to a Server Action. Reach for a BFF route only when something outside RSC must
address it by URL.

### Where code lives (single-home rule)

One category → one home. Do not reintroduce root-level `types/`, `hooks/`, or `contexts/`.

- Shared types → `lib/types/` · Shared React hooks → `lib/hooks/` · Shared contexts → `lib/` (or the feature that owns them)
- Feature server logic → `lib/actions/<domain>/` · Feature UI → `components/<domain>/`
- Design-system primitives → `components/ui/` (must not import app/feature code) · App shell → `components/layout/`
- Cross-cutting plumbing (no domain logic) → `lib/` (`api-client`, `auth`, `bff`, `config`, `nav`)

## Key Paths

| Area                               | Path                                                                     |
| ---------------------------------- | ------------------------------------------------------------------------ |
| Chat UI shell                      | `components/chat/chat-shell.tsx`                                         |
| BFF route handlers                 | `app/api/v1/*/route.ts`                                                  |
| Thread list context                | `lib/chat/chat-threads-context.tsx`                                      |
| Thread history adapter + sanitizer | `lib/chat/thread-history-adapter.ts`, `lib/chat/thread-sanitizer.ts`     |
| Agent picker + showcase            | `components/chat/agent-picker.tsx`, `components/assistant-ui/thread.tsx` |
| Agent CRUD UI                      | `app/(authenticated)/agents/`                                            |
| Agent CRUD BFF routes              | `app/api/v1/admin/agents/`                                               |
| Entra ID auth helper               | `lib/auth/entra.ts`                                                      |
| Demo auth flag and write policy    | `lib/demo/demo.config.ts`, `lib/demo/demo.ts`                            |
| Demo login endpoint                | `app/api/v1/auth/demo/route.ts`                                          |
| Backend chat router                | `services/api/app/domains/chat/router.py`                                |
| Backend thread router              | `services/api/app/api/v1/threads.py`                                     |
| Backend agent registry             | `services/api/app/domains/chat/agent_registry.py`                        |
| Backend bootstrapper               | `services/api/scripts/sync_cosmos.py`                                    |
| Infrastructure (Bicep)             | `infra/bicep/`                                                           |
| Deploy scripts                     | `infra/scripts/`                                                         |

## Commands

**Frontend (Bun):**

```bash
bun install
bun run dev
bun run typecheck
bun run lint
```

**Backend (uv):**

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
uv run ruff check app
uv run python -m scripts.sync_cosmos --dry-run
uv run python -m scripts.seed_dummy_data   # seed realistic users + usage telemetry
```

**Infrastructure:**

```bash
./infra/scripts/deploy.sh validate   # validate Bicep
./infra/scripts/deploy.sh what-if    # preview changes
./infra/scripts/deploy.sh create     # provision (billable)
./infra/scripts/deploy-frontend.sh  # ZIP-deploy Next.js
./infra/scripts/deploy-backend.sh   # ZIP-deploy FastAPI
```

CD: `.github/workflows/cd.yml` deploys on push to `main` (path-filtered per app) or via `workflow_dispatch`, using the `AZURE_WEBAPP_PUBLISH_PROFILE_{FRONTEND,BACKEND}` secrets, then smoke-checks `/login` and `/health`. It is deploy-only; `ci.yml` owns lint, typecheck, build and e2e.

## Environment Variables

**Frontend (`.env.local`):**

| Variable              | Purpose                                          |
| --------------------- | ------------------------------------------------ |
| `INTERNAL_API_URL`    | Private URL to FastAPI host                      |
| `AUTH_SESSION_SECRET` | HMAC key for signed session cookies              |
| `DEMO_LOGIN_ENABLED`  | Demo login; enabled unless set to `false` or `0` |
| `NEXT_PUBLIC_APP_URL` | Public URL of the frontend                       |
| `ENTRA_TENANT_ID`     | Azure AD tenant ID (Entra auth, optional)        |
| `ENTRA_CLIENT_ID`     | Azure AD app registration client ID              |
| `ENTRA_CLIENT_SECRET` | Azure AD app registration client secret          |
| `ENTRA_REDIRECT_URI`  | Must match Azure AD redirect URI                 |

**Backend (`services/api/.env`):**

| Variable                                 | Purpose                                               |
| ---------------------------------------- | ----------------------------------------------------- |
| `DEFAULT_PROVIDER`                       | AI provider (`azure_openai`, `foundry`, …)            |
| `COSMOS_DB_URL`                          | Cosmos DB endpoint                                    |
| `COSMOS_DB_KEY`                          | Cosmos DB primary key                                 |
| `COSMOS_CHAT_CONTAINER`                  | Container for chat history                            |
| `COSMOS_THREADS_CONTAINER`               | Container for thread metadata                         |
| `COSMOS_THREAD_FILES_CONTAINER`          | Container for thread file resources                   |
| `COSMOS_AGENTS_CONTAINER`                | Container for user-managed agent definitions          |
| `COSMOS_USAGE_CONTAINER`                 | Container for per-turn usage telemetry (`chat_usage`) |
| `COSMOS_USERS_CONTAINER`                 | Container for the Users directory (`user_directory`)  |
| `SKIP_DATABASE`                          | `true` to run in local-only mode                      |
| `FILE_SEARCH_ENABLED`                    | `true` to enable thread file search                   |
| `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`      | AI Foundry project endpoint                           |
| `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME` | Model deployment name                                 |
| `AZURE_AI_FOUNDRY_API_KEY`               | Foundry API key (or managed identity)                 |

### Demo-session policy

`DEMO_LOGIN_ENABLED` is default-on. Setting it to `false` or `0` hides the Demo Login button, makes `POST /api/v1/auth/demo` return 403, and invalidates previously issued cookies carrying `demo: true`.

Demo sessions use the fixed `user:demo` identity and admin navigation role. `internalFetch()` allows all reads plus only `POST /api/v1/chat`, `POST /api/v1/threads`, and `POST /api/v1/threads/{id}/messages`. Agent CRUD, dashboard mutations, thread deletion, file upload/deletion, and every other mutation return 403.

## Memories

You have a long term memory in `.agent/memory`. If you need to search past works or summaries, you can look up into the `.agent/memory/README.md` file.

## Conventions

- **Development phase.** No need to think about supporting old features or preparing backward compatibility.
- **Data persistence.** Keep it simple: use JSON-backed interfaces (Cosmos DB). Maintain a swappable interface so backends can be exchanged (see `FileSearchProvider` ABC pattern in `services/api/app/domains/chat/file_search_base.py` as a model).
- **Package managers.** For JavaScript/TypeScript use `bun` (`bun help`); for Python use `uv` (`uv help`).
- **Session logging.** After each meaningful work session, update both `.agent/memory/YYYY-MM-DD.md` and `.agent/memory/README.md` to keep the daily index in sync with the log file.
- **UI components.** Prefer ShadCN/Radix UI primitives. Use the `shadcn` CLI to add new components. Reuse existing `components/ui/*` before creating variants.
- **Design system (mandated building blocks).** Build summary rows from `components/ui/stat-card.tsx`, data lists from `components/data/data-table-shell.tsx` + `pagination-bar.tsx`, and charts from the theme-aware wrappers in `components/charts/` (read `--chart-*` tokens, never hardcode colors). Follow Fluent 2 tokens with **pure flat** surfaces: no `shadow-*`, `backdrop-blur`, `glass`/`acrylic` or inline `boxShadow` (all shadow tokens are `none`); cards use `bg-card` + 1px `border-border`, floating overlays use a solid surface + 1px `border-border-strong`, modal backdrops use `bg-scrim`; hover = fill change, pressed = darker fill, selected = brand fill or border; type ramp `text-caption|body|subtitle|title3|title2|title1|large-title`, `focus-ring` (outline-based) for keyboard focus, no gradients, glows or heavy glass. Use `PageContainer`/`PageHeader` for page rhythm. Support both light + dark themes. See `.agent/docs/brand-guidelines.md`.
- **Before starting work.** Read `.agent/guidelines/README.md` for application patterns (realtime integration, secrets, RBAC, etc.) if it exists.
- **[MUST FOLLOW]** Before giving a final response, use `ask_user` tool to get feedback from the user for further enhancements. ALWAYS `ask_user` until the user says it is DONE.

## Docs Index

Detailed architecture and integration documentation lives in `.agent/docs/`:

| File                  | Topic                                                                   |
| --------------------- | ----------------------------------------------------------------------- |
| `overview.md`         | High-level feature and architecture summary                             |
| `architecture.md`     | Three-tier topology, BFF pattern, request flows, thread sanitizer       |
| `tech-stack.md`       | Frontend and backend technology choices                                 |
| `authentication.md`   | Demo auth, route protection, BFF identity propagation, Entra ID OAuth2  |
| `agents-and-tools.md` | Agent catalog, CRUD lifecycle, Tool Registry, extending                 |
| `ai-integration.md`   | Microsoft Agent Framework, streaming, tool calling, file search         |
| `backend.md`          | FastAPI service layout, API surface, Cosmos DB integration              |
| `server-actions.md`   | Vertical Slice Architecture, ActionResult envelope, error codes         |
| `brand-guidelines.md` | Fluent 2 tokens, MII colors, typography, shell, page patterns, UI rules |
| `development.md`      | Local setup, daily dev commands                                         |
| `folder-structure.md` | Full directory tree + important file quick-reference                    |
| `azure-deployment.md` | Bicep IaC, Cosmos setup, deployment scripts, app settings               |
| `baseline.md`         | Product and technical baseline, architectural changelog                 |

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

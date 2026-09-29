# Folder Structure

Last updated: 2026-09-19

> Conventions for where code belongs (BFF vs Server Action, single-home rule)
> live in `AGENTS.md` → "Data access convention" / "Where code lives".

```text
AI-ME-Template-Dashboard/
├── .agent/docs/                     # Project docs (this folder)
├── .agent/memory/                   # Session memory index (README.md + YYYY-MM-DD.md logs)
├── app/                             # App Router: pages + BFF route handlers only
│   ├── (authenticated)/             # Dashboard pages behind session checks
│   │   ├── agents/                  # Agent management UI (list, new, [name]/edit)
│   │   └── chat/[threadId]/page.tsx # Direct-link thread route (deep-link support)
│   ├── (public)/login/              # Login server page + login-client.tsx
│   └── api/
│       ├── auth/callback/azure-ad/  # Entra ID OAuth2 callback handler
│       └── v1/
│           ├── auth/                # login/logout/me + entra/start + demo route
│           ├── admin/agents/        # BFF proxy for agent CRUD (route + [name] + available-tools)
│           ├── chat/route.ts        # SSE chat proxy (bespoke: body shaping + provider error copy)
│           ├── threads/             # thread metadata + message history + files proxy
│           ├── agents/route.ts      # public agent registry (read-only)
│           ├── capabilities/route.ts
│           └── jobs/                # demo long-running job APIs
├── components/
│   ├── agents/                      # agent-form (shared create/edit) + agent-card (catalog grid)
│   ├── assistant-ui/                # assistant-ui renderers/composer
│   ├── charts/                      # theme-aware Recharts wrappers (index + lazy loader)
│   ├── chat/                        # chat shell + thread sidebar
│   ├── data/                        # data-table shell + pagination
│   ├── feedback/                    # progress/status components
│   ├── layout/                      # app shell: Fluent app bar (topbar), NavDrawer (sidebar), page header + breadcrumbs,
│   │                                #   command-palette, theme-toggle, user-menu
│   └── ui/                          # design-system primitives incl. stat-card (must NOT import app code)
├── lib/                             # shared cross-cutting infra (no feature/domain logic)
│   ├── actions/                     # server-action vertical slices (per-domain business logic)
│   ├── agents/types.ts              # client agent types + BFF fetch helpers
│   ├── api-client/                  # internalFetch/internalJson + generated OpenAPI schema
│   ├── auth/                        # get-session, entra, require-auth, request-security
│   ├── bff/                         # proxyToBackend() — the one shared BFF transport helper
│   ├── chat/                        # chat client utilities + contexts (thread sync, adapters)
│   ├── config/                      # env, backend base URL, constants
│   ├── demo/                        # demo flag, session policy, mutation allowlist
│   ├── hooks/                       # shared React hooks (use-toast, useJobStream)
│   ├── nav/                         # static menu, sections, resolver, breadcrumbs, shell meta
│   ├── types/                       # shared TS types (api envelopes, session, nav)
│   ├── dashboard-context.tsx        # app-shell context provider (was contexts/)
│   ├── utils.ts                     # cn() + misc helpers
│   └── export-utils.ts              # multi-format export logic (Excel, PDF, CSV)
├── services/api/                    # FastAPI backend (owns its own agents/ for deploy packaging)
│   ├── agents/default.yaml          # Built-in "AI-ME Assistant" agent (loaded via settings.agents_dir)
│   ├── app/
│   │   ├── api/v1/                  # HTTP routers for layered domains (agents, threads, users,
│   │   │                            #   analytics, logs, models — observability from chat_usage)
│   │   ├── domains/                 # self-contained vertical domains
│   │   │   └── chat/                # chat router/services, registry/repo, file-search providers
│   │   │       ├── tool_registry.py # single name-to-callable binding map
│   │   │       └── tools/           # calc.py, mermaid.py, misc.py, search.py, tables.py
│   │   ├── core/                    # settings/security helpers
│   │   ├── db/                      # Cosmos gateway
│   │   ├── repositories/            # data access (message/thread/usage/user)
│   │   ├── services/                # shared/cross-cutting services (usage_metrics, hello demo)
│   │   └── schemas/                 # shared response schemas
│   ├── scripts/sync_cosmos.py       # Bootstrapper: seed agents + reconcile containers
│   ├── scripts/seed_dummy_data.py   # Seed realistic users + usage telemetry for the dashboards
│   ├── main.py                      # FastAPI entrypoint + lifespan (registry init, seeding)
│   └── pyproject.toml
├── infra/
│   ├── bicep/                       # IaC templates
│   │   ├── main.bicep               # Subscription-scoped root template
│   │   ├── main.bicepparam          # Parameter values (regions, names, model)
│   │   └── modules/                 # appservice / cosmos / openai
│   └── scripts/                     # provision + deploy
│       ├── deploy.sh                # Wrapper: validate / what-if / create
│       ├── deploy-frontend.sh       # ZIP-deploy Next.js standalone to App Service
│       └── deploy-backend.sh        # ZIP-deploy FastAPI (uv → requirements.txt, Oryx build)
├── AGENTS.md                        # Agent assistant playbook (this project)
├── CLAUDE.md                        # Assistant playbook (Claude)
└── GEMINI.md                        # Assistant playbook (Gemini)
```

## Important files for chat sync

- Client thread sync: `lib/chat/chat-threads-context.tsx`
- Client history adapter: `lib/chat/thread-history-adapter.ts`
- Thread sanitizer: `lib/chat/thread-sanitizer.ts`
- BFF thread routes: `app/api/v1/threads/*`
- Backend thread router: `services/api/app/api/v1/threads.py`
- Backend thread file router: `services/api/app/api/v1/thread_files.py`
- Backend message persistence endpoint: `services/api/app/api/v1/threads.py`
- Chat usage telemetry: `services/api/app/domains/chat/chat_service.py`
- Client thread file cache: `lib/chat/thread-files.ts`

## Important files for agent management

- Agent list / CRUD UI: `app/(authenticated)/agents/`
- Shared agent form: `components/agents/agent-form.tsx`
- Client types + fetch helpers: `lib/agents/types.ts`
- BFF admin routes: `app/api/v1/admin/agents/`
- Backend CRUD router: `services/api/app/api/v1/agents.py`
- In-memory registry: `services/api/app/domains/chat/agent_registry.py`
- Cosmos persistence: `services/api/app/domains/chat/agent_repository.py`

## Important files for authentication

- Session encode/decode and cookie writes: `lib/actions/auth/auth.repository.ts`
- Authenticated layout/session guard: `app/(authenticated)/layout.tsx`
- Entra ID helper (server-only): `lib/auth/entra.ts`
- Entra start route: `app/api/v1/auth/entra/start/route.ts`
- Entra callback route: `app/api/auth/callback/azure-ad/route.ts`
- Login page: `app/(public)/login/page.tsx`
- Login client: `app/(public)/login/login-client.tsx`
- Demo login route: `app/api/v1/auth/demo/route.ts`
- Demo enablement and write allowlist: `lib/demo/demo.config.ts`
- Demo session enforcement: `lib/demo/demo.ts` and `lib/api-client/internal-fetch.ts`

The quick path is: login route writes a signed HTTP-only session, protected
layouts/BFF handlers read it, and `internalFetch` applies the demo mutation
policy before any server-side call reaches FastAPI.

## Important files for file search

- Public facade (entry point for routes & tools): `services/api/app/domains/chat/file_search.py`
- Provider ABC + shared models + persistence: `services/api/app/domains/chat/file_search_base.py`
- Foundry implementation: `services/api/app/domains/chat/file_search_foundry.py`
- Per-request context (thread/user IDs): `services/api/app/domains/chat/request_context.py`

## Important files for chat UI

- Chat shell + header: `components/chat/chat-shell.tsx`
- Agent picker dropdown: `components/chat/agent-picker.tsx`
- Thread view (welcome, messages, composer): `components/assistant-ui/thread.tsx`
- Tool call renderer: `components/assistant-ui/tool-fallback.tsx`
- Agent context + data fetching: `lib/chat/agent-context.tsx`

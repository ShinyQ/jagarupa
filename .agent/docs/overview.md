# Project Overview — MII Template Dashboard

Last updated: 2026-09-19

## Introduction

**MII Template Dashboard** is a production-ready, full-stack boilerplate designed for building scalable, authenticated AI applications. It provides a robust foundation for enterprise-grade AI chat interfaces, operational dashboards, and multi-agent systems, tailored specifically for deployment on Azure infrastructure.

Unlike simple AI wrappers, this project implements a true separated-frontend-backend architecture. It ensures that sensitive AI provider credentials, prompts, and database logic remain secure on the backend, while the frontend delivers a highly responsive, modern user experience.

## Core Architecture

The system is composed of three primary layers:

1. **Frontend (Next.js 16 App Router)**
   - Delivers a highly interactive UI built with React 19, Tailwind CSS v4, and Radix UI.
   - Provides an authenticated dashboard shell, complex data tables, and a rich streaming chat interface using `assistant-ui`.
   - Incorporates a Backend-for-Frontend (BFF) via `app/api/v1/*` Route Handlers, ensuring the browser never communicates directly with the backend.

2. **Backend (FastAPI & Python 3.11+)**
   - Handles all complex business logic, agent orchestration, and database interactions.
   - Leverages the **Microsoft Agent Framework** to support multiple AI providers (Azure OpenAI, Azure AI Foundry, Anthropic, Bedrock) via a declarative YAML-based agent registry.
   - Exposes versioned endpoints (`/api/v1/*`) tailored for the frontend proxy.

3. **Data & Persistence (Azure Cosmos DB & LocalStorage)**
   - Implements a hybrid "local-first" storage mechanism.
   - Thread metadata and chat history are instantly saved to the browser's `localStorage` for zero-latency UX.
   - The assistant-ui history adapter synchronizes messages through the thread API to Azure Cosmos DB, allowing cross-device continuity. The chat endpoint separately writes per-turn usage telemetry.

## Key Features & Capabilities

- **Multi-Agent Streaming Chat:** A flexible chat interface capable of streaming responses, rendering Markdown/Mermaid diagrams, and handling multimodal file attachments. An agent showcase welcome screen lets users discover and select from all YAML-defined agents via interactive cards with contextual starter prompts. The header `AgentPicker` dropdown allows switching agents at any time.
- **Streaming Loading Indicators:** A three-dot bouncing animation inside the assistant bubble signals when the agent is thinking or executing a tool call. Tool calls are rendered as collapsible cards with a spinner during execution, check/error icons on completion, and expandable args/result sections.
- **Functional Playground:** The `/playground` page runs one-shot completions against the real streaming chat backend (`POST /api/v1/chat`). Users pick an agent, supply an optional system prompt (prepended as a leading `system` message), and the SSE stream is aggregated server-side into a single response with latency timing. See `lib/actions/playground/`.
- **Dynamic Tool Calling:** The AI agents have access to a rich `TOOL_REGISTRY` in the backend, enabling them to execute functions like generating Risk Matrices, SWOT analyses, and fetching real-time data dynamically.
- **Robust Persistence Strategy:** The application functions smoothly even if the database is offline, automatically falling back to local cache, and seamlessly hydrating from Cosmos DB when reconnected. Failed writes queue in a durable outbox (`lib/chat/sync-outbox.ts`) and replay on reconnect.
- **Operational Dashboards:** Redesigned Home, Analytics, Models, Users, and Logs pages built on a shared design system — KPI `StatCard` tiles, theme-aware Recharts wrappers (`components/charts/`), and a standardized data-table shell with server-side pagination. FastAPI records per-turn usage/telemetry (model, tokens, latency, estimated cost) to `chat_usage`; Analytics exposes `/overview` and `/models` aggregations over those records.
- **Data Export & Analytics:** The analytics dashboard exports multi-format reports (Excel, PDF, consolidated CSV) via robust server-side utilities (`lib/export-utils.ts`).
- **Enterprise Design System:** Full **light + dark** themes (initialized server-side from the `theme` cookie in `app/layout.tsx`), a ⌘K **command palette** for RBAC-filtered nav wayfinding (`components/layout/command-palette.tsx`), a named elevation scale (`shadow-elevation-1|2|3`), and section-grouped sidebar navigation (Workspace → AI → Observability → Administration → Developer). See [Brand & UI Guidelines](brand-guidelines.md).
- **Settings:** A dedicated `/settings` page with Profile, Appearance (theme picker), API Keys, and Notifications tabs.
- **Security & Authentication:** Features a robust authentication wrapper with signed HTTP-only cookies plus optional Entra ID (Azure AD) OAuth2. Protected routes ensure that only authorized sessions can access the dashboard and API endpoints. User identity is securely forwarded from the BFF to the backend for scoped data access.
- **Controlled Demo Access:** The optional one-click demo session has full read access and can create a thread, persist chat messages, and stream chat. Central policy in `lib/demo/` blocks other writes (including agent CRUD, thread deletion, and file upload); disabling `DEMO_LOGIN_ENABLED` also invalidates previously issued demo sessions.

## Interaction Flow

```mermaid
sequenceDiagram
    participant User
    participant NextJS as Next.js UI
    participant Proxy as Next.js BFF (app/api/v1/*)
    participant FastAPI as FastAPI Backend
    participant DB as Azure Cosmos DB
    participant AI as Azure OpenAI / Foundry

    User->>NextJS: Opens Dashboard / Chat
    NextJS->>Proxy: Authenticated Request
    Proxy->>FastAPI: Forwards with X-User-Id
    FastAPI->>DB: Fetch/Persist Thread Data
    FastAPI->>AI: Agent Execution (Tools + LLM)
    AI-->>FastAPI: Streaming Tokens
    FastAPI-->>Proxy: SSE Stream
    Proxy-->>NextJS: Forward Stream
    NextJS-->>User: Rendered Response
```

## Why This Template?

1. **Enterprise-Ready Defaults:** Pre-configured for Azure environments with idempotency scripts (`sync_cosmos.py`) and robust error handling.
2. **Developer Experience:** Enforces strict type-checking, formatting (`ruff`, `eslint`), and clear folder segregation (Vertical Slices for Server Actions).
3. **Extensibility:** The bundled default agent is YAML-backed with a code fallback, while non-default agents are managed through Cosmos-backed runtime CRUD. New features follow a predictable `Action -> Service -> Repository` pattern.

## Further Reading

- [Architecture Details](architecture.md)
- [Backend & FastAPI](backend.md)
- [AI & Agent Integration](ai-integration.md)
- [Brand & UI Guidelines](brand-guidelines.md)
- [Deployment Guide](azure-deployment.md)

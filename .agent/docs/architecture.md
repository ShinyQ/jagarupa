# Architecture & System Topology

Last updated: 2026-09-19

This document provides a highly detailed description of the structural topology of the **MII Template Dashboard**. The architecture is explicitly designed around a rigorous **Separation of Concerns (SoC)**, ensuring that AI orchestration, database logic, and provider secrets remain isolated within a secure backend, while the frontend acts as a high-performance presentation layer.

## 1. High-Level Runtime Topology

The application operates across three distinct tiers:

1. **Presentation Layer (Browser & Next.js UI)**
2. **Server Transport Layer (BFF Route Handlers and Server Actions)**
3. **Business Logic & AI Layer (FastAPI Service)**

```mermaid
graph TD
    Browser[Web Browser]

    subgraph NextJS["Next.js 16 (Frontend & BFF)"]
        UI["App Router UI Components\n(React 19, Tailwind)"]
        SA["Server Actions\n(Form & UI Mutations)"]
        Proxy["Backend-for-Frontend Route Handlers\n(app/api/v1/*)"]
    end

    subgraph FastAPI["FastAPI Service (Backend)"]
        ChatAPI["/api/v1/chat\n(Streaming Agent Runtime)"]
        ThreadsAPI["/api/v1/threads\n(Metadata & Message Sync)"]
        ThreadFilesAPI["/api/v1/threads/{id}/files\n(Thread File Search Resources)"]
        AgentsAPI["/api/v1/agents\n(Registry & Discovery)"]
    end

    subgraph Persistence["Hybrid Persistence"]
        Local["Browser localStorage\n(Zero-latency Cache)"]
        Cosmos["Azure Cosmos DB\n(Persistent Sync Storage)"]
    end

    Browser -->|Renders & Interacts| UI
    UI -->|Mutates State| SA
    UI -->|API Fetch| Proxy
    SA -->|Direct internalFetch| ChatAPI
    SA -->|Direct internalFetch| ThreadsAPI
    Proxy -->|Authenticated Forwarding| ChatAPI
    Proxy -->|Authenticated Forwarding| ThreadsAPI
    Proxy -->|Authenticated Forwarding| ThreadFilesAPI
    Proxy -->|Authenticated Forwarding| AgentsAPI

    UI -.->|Immediate Fallback| Local
    ThreadsAPI -->|Sync & Hydrate| Cosmos
    ChatAPI -->|Usage Telemetry| Cosmos
    ThreadFilesAPI -->|Upload Metadata| Cosmos
```

## 2. Core Architectural Patterns

### The Backend-for-Frontend (BFF) Pattern

The Next.js application does not expose the FastAPI backend directly to the browser. Client-side API calls use `app/api/v1/*` Route Handlers as the BFF (there is no root proxy middleware). Server Actions do **not** call those browser-facing handlers: their service layer calls FastAPI directly through the server-only `lib/api-client/internal-fetch.ts`.

- **Security:** Each BFF handler validates the session cookie (via `requireAuthenticatedUser`), extracts the authenticated user's identity, and injects secure headers (e.g., `X-User-Id`, `X-User-Email`) before forwarding through `internalFetch`. Server-side service calls use the same internal transport and mutation policy without a browser/BFF round trip.
- **Credential Hiding:** Azure OpenAI keys, Cosmos DB credentials, and the internal FastAPI URL are never exposed to browser code.

### Hybrid "Local-First" Chat Persistence

To guarantee an uninterrupted user experience, the system implements a resilient dual-storage mechanism:

- **Local Storage (Immediate):** Every chat thread and message is immediately stored in `localStorage` via `lib/chat/thread-store.ts`. If the backend database is unreachable or disabled (`SKIP_DATABASE=true`), the user can continue chatting without interruption.
- **Cosmos DB Synchronization (Persistent):** When enabled, the frontend history adapter persists each message to Azure Cosmos DB via `POST /api/v1/threads/{threadId}/messages`. Failed writes are queued in a durable outbox (`lib/chat/sync-outbox.ts`) and replayed on reconnect. Separately, the backend records a per-turn usage/telemetry record (model, tokens, latency) to the `chat_usage` container for the logs/analytics domains. The frontend periodically hydrates its local cache from `/api/v1/threads/{threadId}/messages`, ensuring cross-device continuity.

### Vertical Slices for UI Domains

While the AI logic lives in Python, the Next.js frontend handles non-chat UI mutations (e.g., Analytics exports, User Management, Jobs) using strictly typed Server Actions located in `lib/actions/{domain}`. Each domain contains its own `.actions.ts`, `.service.ts`, `.repository.ts`, and `.types.ts`.

## 3. Key Request Flows

### Streaming a Chat Message

1. **User Input:** The user submits a prompt in the Next.js UI (`chat-shell.tsx`).
2. **Proxy Forwarding:** The Next.js BFF Route Handler (`app/api/v1/chat/route.ts`) receives the POST request, appends the `X-User-Id` header based on the active session, and forwards it to FastAPI's `POST /api/v1/chat`.
3. **Agent Orchestration:** FastAPI instantiates the requested Agent (from YAML definition), binds the required tools, and initiates a request to the configured AI Provider (e.g., Azure OpenAI).
4. **SSE Streaming:** The AI Provider streams tokens back to FastAPI, which formats them into Server-Sent Events (SSE) and pipes them through the Next.js BFF route directly to the browser via `assistant-ui`.
5. **Persistence and Telemetry:** FastAPI emits `[DONE]` and records a best-effort per-turn telemetry row in `chat_usage`; it does **not** write the completed conversation turn. The assistant-ui history adapter appends each user/assistant message through `POST /api/v1/threads/{threadId}/messages`, with local cache and outbox retry handled in `lib/chat/thread-history-adapter.ts`.

### Thread Hydration (Opening an Existing Chat)

1. **Client Adapter Call:** The frontend's `thread-history-adapter.ts` attempts to fetch history via `GET /api/v1/threads/{threadId}/messages`.
2. **Thread Sanitization:** Before the messages are handed to the AssistantUI runtime, `lib/chat/thread-sanitizer.ts` normalises the raw data — it strips tool-call residue, deduplicates messages by ID, repairs broken assistant turns, and enforces a strict alternating user/assistant pattern. This prevents runtime errors when Cosmos history contains partial or malformed turns.
3. **Server Resolution:** If Cosmos DB is active, the backend returns the canonical message history. The frontend updates its `localStorage` with this definitive truth.
4. **Fallback:** If the request fails (e.g., 503 Service Unavailable because `SKIP_DATABASE=true`), the adapter gracefully falls back to reading strictly from `localStorage`.

### Demo Session and Mutation Policy

Demo login is enabled unless `DEMO_LOGIN_ENABLED` is explicitly `false` or `0`. The signed session carries `demo: true`; session decoding rejects an existing demo cookie after the flag is disabled. All FastAPI calls converge on `internalFetch`, which permits reads and only the chat conversation writes listed in `lib/demo/demo.config.ts`. Other mutations, including agent management, thread deletion, and file upload, fail with `DemoReadOnlyError` before reaching FastAPI.

```mermaid
sequenceDiagram
    participant Browser
    participant Auth as Session decoder
    participant Transport as internalFetch
    participant Policy as Demo mutation policy
    participant API as FastAPI

    Browser->>Auth: Send signed session cookie
    Auth->>Auth: Verify signature, expiry, and demo flag
    Browser->>Transport: BFF request or Server Action mutation
    Transport->>Policy: Check method and FastAPI path
    alt Read or allowlisted chat write
        Policy-->>Transport: Allow
        Transport->>API: Forward request
    else Other mutation
        Policy-->>Browser: 403 Demo mode is read-only
    end
```

### Direct Thread URL Access

A dynamic route at `app/(authenticated)/chat/[threadId]/page.tsx` enables deep-linking to any thread by ID. The route hydrates the thread from localStorage or Cosmos and scrolls to the active conversation — users can share or bookmark chat permalinks.

### Thread File Search Flow

1. **Upload via BFF:** The chat composer uploads file payloads to `POST /api/v1/threads/{threadId}/files`.
2. **Provider Ingestion:** FastAPI routes the upload through `app/domains/chat/file_search.py` — a provider-agnostic facade backed by a `FileSearchProvider` ABC (`file_search_base.py`). The current implementation delegates to `FoundryFileSearchProvider` (`file_search_foundry.py`), which stores files in a thread-scoped Foundry vector store and persists metadata in Cosmos (`thread_file_resources`).
3. **Tool Grounding:** During chat streaming, the `search_uploaded_thread_files` tool reads per-request context (`thread_id`, `user_id` set via `request_context.py`) and queries the active file search provider.
4. **Cleanup:** Deleting a thread triggers provider-level cleanup (files and vector stores) and removes the corresponding Cosmos metadata.
5. **Extensibility:** A new vector store backend only requires implementing `FileSearchProvider` and adding an `elif` branch in `get_file_search_provider()` in `file_search.py`.

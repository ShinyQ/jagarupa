# Backend Service (FastAPI)

Last updated: 2026-09-19

This document provides a comprehensive overview of the Python/FastAPI backend located in `services/api/`. This service acts as the central brain of the application, responsible for AI orchestration, tool execution, and database persistence.

## 1. Service Layout & Responsibilities

The backend is structured to promote maintainability and separation of concerns:

- `main.py`: The core application entrypoint. It defines the FastAPI application, configures CORS, handles global exception mapping, and manages the application lifecycle (e.g., triggering the Cosmos DB bootstrap process and loading the Agent Registry on startup).
- `app/core/config.py`: Centralized Pydantic settings management. It reads all necessary environment variables (Cosmos DB, AI Providers, runtime flags) and validates them at startup.
- `app/domains/chat/`: The most critical domain. Contains the streaming chat router, the dynamic tool registry, the YAML-based agent loader (`agent_service.py`), the provider client factory (`client_factory.py`), per-request context management (`request_context.py`), and a provider-agnostic file search layer: `file_search_base.py` (ABC + shared persistence), `file_search_foundry.py` (Foundry implementation), and `file_search.py` (public facade consumed by API routes and tools).
- `app/api/v1/`: Versioned API routers handling strictly defined domains:
  - `threads.py`: Handles CRUD operations for chat threads and historical message retrieval.
  - `thread_files.py`: Handles per-thread document uploads/list/delete for Foundry-backed file search.
  - `agents.py`: Runtime agent CRUD (`/api/v1/admin/agents`, backed by the Cosmos agent registry).
  - `analytics.py`, `logs.py`, `models.py`: Read-only observability domains sourced from the `chat_usage` telemetry container. `logs.py` supports server-side pagination.
  - `users.py`: Serves the Users directory from the dedicated `user_directory` container.
- `app/repositories/`: Data-access layer — `message_repository.py`, `thread_repository.py`, `usage_repository.py` (cross-partition usage/telemetry queries), `user_repository.py`.
- `app/services/usage_metrics.py`: Shared derivation of usage KPIs consumed by the analytics/logs/models routers; estimated cost uses `USAGE_COST_PER_1K_TOKENS`.
- `app/db/cosmos.py`: The Cosmos gateway (client construction + lifecycle `close()`).
- `scripts/sync_cosmos.py`: An idempotent bootstrapping utility that automatically provisions Azure Cosmos DB databases, containers, and indexing policies to ensure the environment is always ready.
- `scripts/seed_dummy_data.py`: Seeds realistic dummy data (users + usage records) so the Users/Analytics dashboards render meaningfully out of the box.

## 2. Exposed API Surface

The backend exposes a highly versioned API surface under `/api/v1/`. Note that **none of these endpoints are accessible directly by the browser**; they are exclusively called by the Next.js proxy.

### Chat & Agents

- `POST /api/v1/chat`: The primary streaming endpoint. Accepts a message history, an optional target `agent` ID, an optional `model` override, and a `threadId` for linkage. Returns an SSE (Server-Sent Events) stream.
- `GET /api/v1/agents`: Returns a JSON array of all successfully loaded YAML agents, including their descriptions and supported tools, allowing the frontend to render the Agent Picker UI.
- `GET /api/v1/capabilities`: Informs the client about multimodal and thread-file-search limits.
- `/api/v1/admin/agents` (`GET` / `POST` / `GET|PUT|DELETE /{name}`, `GET /available-tools`): Runtime CRUD for user-managed agents (the built-in `default` agent is read-only). See `agents-and-tools.md`.

### Observability (Usage Telemetry)

Sourced from the `chat_usage` container, which the chat router populates once per completed or failed turn (model, token counts, latency, status, and truncated input/output):

- `GET /api/v1/analytics/overview`: Aggregated call count, average latency, error rate, and estimated cost.
- `GET /api/v1/analytics/models`: Per-model call, token, and estimated-cost aggregation for a selected range.
- `GET /api/v1/logs`: Server-side paginated per-turn log entries for the Logs page.
- `GET /api/v1/models`: Per-model usage rollups for the Models page.
- `GET /api/v1/users`: Directory rows from the `user_directory` container (paginated).

### Thread & Persistence Sync

- `POST /api/v1/threads`: Creates or updates metadata (title, pinned status) for a specific thread.
- `GET /api/v1/threads`: Retrieves all thread metadata belonging to the authenticated user.
- `DELETE /api/v1/threads/{thread_id}`: Soft-deletes thread metadata (`isDeleted`/`deletedAt`) and cleans up thread file-search resources. Message and usage records are retained, preserving analytics history.
- `GET /api/v1/threads/{thread_id}/messages`: Retrieves the chronologically ordered message history for a specific thread.
- `POST /api/v1/threads/{thread_id}/messages`: Idempotently upserts one rich assistant-ui message, including branch, content, status, and attachment metadata.
- `GET /api/v1/threads/{thread_id}/files`: Lists searchable files attached to a thread.
- `POST /api/v1/threads/{thread_id}/files`: Uploads and ingests a file into the thread vector store.
- `DELETE /api/v1/threads/{thread_id}/files/{file_id}`: Removes a file from thread resources.

## 3. Azure Cosmos DB Integration

The backend is deeply integrated with Azure Cosmos DB to provide durable storage for chat histories.

### Configuration Driven

The integration relies on `app/core/config.py` evaluating the following variables:

- `COSMOS_DB_URL` & `COSMOS_DB_KEY`
- `COSMOS_DB_DATABASE` (default: `ai-me-chat`)
- `COSMOS_CHAT_CONTAINER` (default: `chat_history`, partitioned by `/conversationId`)
- `COSMOS_THREADS_CONTAINER` (default: `thread_metadata`, partitioned by `/userId`)
- `COSMOS_THREAD_FILES_CONTAINER` (default: `thread_file_resources`, partitioned by `/threadId`)
- `COSMOS_AGENTS_CONTAINER` (default: `agent_definitions`, partitioned by `/name`)
- `COSMOS_USAGE_CONTAINER` (default: `chat_usage`, partitioned by `/userId`) — per-turn usage/telemetry
- `COSMOS_USERS_CONTAINER` (default: `user_directory`, partitioned by `/id`) — Users directory
- `USAGE_COST_PER_1K_TOKENS` (default: `0`) — blended rate used to estimate costs in analytics and logs
- `FILE_SEARCH_ENABLED`, `MAX_THREAD_FILE_ITEMS`, `FILE_SEARCH_ALLOWED_MIME_TYPES`
- `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME`, `AZURE_AI_FOUNDRY_API_KEY`

### Best-Effort Bootstrapping

When `main.py` starts, it invokes a "best-effort" bootstrap. If `SKIP_DATABASE=false` and Cosmos credentials exist, it connects to Azure and ensures the database, containers, and proper indexing policies exist. If the DB is unreachable, the backend logs a warning but _does not crash_. Instead, thread endpoints gracefully return `503 Service Unavailable`, prompting the frontend to rely on its local cache.

### History Persistence and Chat Telemetry

Conversation history and telemetry have separate write paths:

- `lib/chat/thread-history-adapter.ts` appends every assistant-ui message locally, then calls `POST /api/v1/threads/{thread_id}/messages` through the BFF/outbox. `threads.py` and `message_repository.py` own the durable `chat_history` upsert.
- `app/domains/chat/chat_service.py` does not persist the completed turn. Its stream-finalization path writes one best-effort record through `usage_repository.py` to `chat_usage`; failures are logged and never break the SSE stream.
- Deleting a thread only hides its metadata and removes file-search resources. Retained message/usage rows keep historical analytics intact.

## 4. Multi-Tenant Identity Handling

The backend is entirely stateless but relies on identity headers injected by the Next.js BFF proxy to enforce multi-tenancy.

- Every request to `/api/v1/threads/*` is scoped by the `X-User-Id` header.
- A user can only fetch, modify, or delete threads that match their `X-User-Id`.
- This ensures that even though the backend uses a single Cosmos DB database, user data remains strictly isolated.

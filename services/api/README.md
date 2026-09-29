# AI-ME Template API (FastAPI)

Python stack: **[uv](https://docs.astral.sh/uv/)** for environments and lockfile, **[ruff](https://docs.astral.sh/ruff/)** for linting and formatting.

## Setup

```bash
cd services/api
uv sync                    # creates .venv and installs deps + dev (ruff)
cp .env.example .env
```

For local-only development, set `SKIP_DATABASE=true`; thread persistence, agent CRUD, analytics, logs, models, and users require Cosmos DB. Real chat still requires one configured AI provider (`DEFAULT_PROVIDER`, `DEFAULT_MODEL`, and its endpoint/credentials or managed identity). When Cosmos is enabled, configure its endpoint/database/container settings and credentials or managed identity. Never expose database or provider credentials to the frontend.

## Run

```bash
uv run uvicorn main:app --reload --port 8000
```

## HTTP API

Browser-facing BFF handlers authenticate the signed session and send `X-User-Id` (plus `X-User-Email` where needed) to FastAPI. Most data endpoints require this BFF-provided `X-User-Id` header.

| Method and path                                      | Notes                                                                           |
| ---------------------------------------------------- | ------------------------------------------------------------------------------- |
| `GET /health`                                        | Unversioned probe                                                               |
| `GET /api/v1/hello`                                  | Sample envelope with `data` + `meta.requestId`                                  |
| `GET /api/v1/items`                                  | Paged sample list                                                               |
| `POST /api/v1/chat`                                  | Agent Framework SSE chat; records usage telemetry but does not persist messages |
| `GET /api/v1/agents`                                 | Active agent summaries                                                          |
| `GET /api/v1/capabilities`                           | Multimodal and file-search limits                                               |
| `GET /api/v1/admin/agents/available-tools`           | Registered tool metadata                                                        |
| `GET, POST /api/v1/admin/agents`                     | List/create non-default agents                                                  |
| `GET, PUT, DELETE /api/v1/admin/agents/{name}`       | Read/update/delete a non-default agent                                          |
| `GET, POST /api/v1/threads`                          | List or upsert user-scoped thread metadata                                      |
| `DELETE /api/v1/threads/{thread_id}`                 | Soft-delete metadata and clean file-search resources; analytics remain          |
| `GET, POST /api/v1/threads/{thread_id}/messages`     | List or idempotently upsert rich message history                                |
| `GET, POST /api/v1/threads/{thread_id}/files`        | List/upload thread-search files                                                 |
| `DELETE /api/v1/threads/{thread_id}/files/{file_id}` | Remove a thread-search file                                                     |
| `GET /api/v1/analytics/overview?range=30d`           | Usage KPI summary                                                               |
| `GET /api/v1/analytics/models?range=30d`             | Model usage/token/cost summary                                                  |
| `GET /api/v1/logs`                                   | Paginated per-turn usage logs                                                   |
| `GET /api/v1/models`                                 | Observed/configured model summaries                                             |
| `GET /api/v1/users`                                  | Paginated user directory                                                        |

## Lint and format

```bash
uv run ruff check .
uv run ruff format .
```

## Lockfile

- **`uv.lock`** — commit this; reproduce installs with `uv sync --frozen` in CI.

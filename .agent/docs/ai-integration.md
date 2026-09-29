# AI Integration & Multi-Agent Runtime

Last updated: 2026-09-19

This document details the core AI mechanics of the application, focusing on how the backend utilizes the **Microsoft Agent Framework** to orchestrate dynamic, multi-agent conversations, process tool calls, and handle multimodal inputs.

## 1. The Microsoft Agent Framework Foundation

Instead of directly wrapping raw HTTP calls to OpenAI or Anthropic, the backend uses the `agent-framework-core` and its associated provider packages. This creates a unified abstraction layer over different Large Language Models (LLMs).

### The Client Factory (`client_factory.py`)

This module is responsible for interpreting the environment variables (e.g., `DEFAULT_PROVIDER`) and instantiating the correct underlying SDK client.

- It supports seamless switching between `azure-openai`, `azure-foundry`, `openai`, `anthropic`, and `bedrock`.
- When an agent definition requests a specific deployment or model, the factory ensures the request is routed securely to the correct infrastructure using the backend's hidden credentials.

## 2. Default YAML and Cosmos Agent Lifecycle

The only bundled declarative definition is `services/api/agents/default.yaml`. Non-default runtime agents are persisted in the Cosmos `agent_definitions` container and managed through `/api/v1/admin/agents`.

### Loading Pipeline

1. During FastAPI lifespan startup (`main.py`), `AgentRegistry.load_from_dir` loads only the default YAML when Cosmos is configured.
2. YAML bindings are resolved against `TOOL_REGISTRY`; a malformed definition is logged and skipped.
3. Non-default documents are then loaded from Cosmos into the same in-memory registry. Runtime CRUD updates both Cosmos and the process-local registry.
4. In local-only mode, the registry loads only the `*.yaml`/`*.yml` files present on disk.
5. If the directory is absent, empty, or every YAML is invalid, `AgentRegistry` builds a default agent in code from provider settings and `AGENT_SYSTEM_PROMPT`.

## 3. Streaming Chat Execution Flow

When the Next.js proxy forwards a request to `POST /api/v1/chat`, the following orchestration occurs:

1. **Resolution:** The router inspects the incoming JSON payload to identify the requested `agent`. It retrieves the pre-parsed YAML configuration from the cache.
2. **Binding:** It dynamically constructs an `Agent` object using the Agent Framework, attaching only the specific Python functions from the `TOOL_REGISTRY` that the YAML file requested.
3. **Execution:** The router invokes the agent, passing the user's message history.
4. **SSE Formatting:** As the LLM generates tokens, the framework yields them. The `router.py` translates these yields into strict Server-Sent Events (SSE) formatted as `text-delta`, `tool-call`, and `tool-result`.
5. **Client Rendering:** The Next.js frontend (`assistant-ui`) consumes this exact SSE stream, rendering markdown, code blocks, and UI states for tool executions in real-time.

## 4. Tool Calling (Function Calling)

The AI integration heavily relies on the LLM's native Function Calling capabilities.

- When the LLM decides it needs external data (e.g., the current time, a risk matrix template), it emits a tool call event.
- The Agent Framework halts token generation, executes the registered Python function from `services/api/app/domains/chat/tools/`, and feeds the result back into the LLM context.
- The LLM then resumes streaming, summarizing or utilizing the newly acquired data.
- **Guidance:** All tools are designed to be deterministic and pure (transforming data rather than mutating state) to ensure predictable AI behavior and easy debugging.

Tool implementations are grouped in `tools/calc.py`, `mermaid.py`, `misc.py`, `search.py`, and `tables.py`; `tools/__init__.py` exports them and `tool_registry.py` provides the binding map. Extensions must update both exports and the registry before an agent can reference the new name.

## 5. Multimodal Capabilities

The AI runtime supports multimodal inputs (images and documents) natively.

1. The frontend uploads files directly in the chat interface.
2. The Next.js BFF forwards these as Base64 encoded Data URIs or URLs within the chat message payload.
3. The FastAPI backend validates the MIME types (`image/jpeg`, `image/png`, `application/pdf`) and total payload size against the limits defined in `app/core/config.py` (`MAX_ATTACHMENT_SIZE_MB`).
4. Valid attachments are parsed into Agent Framework native `ContentItem` objects and passed into the LLM's vision/context window for analysis.

## 6. Thread File Search

Thread file search is separate from inline multimodal attachments and is built on a **provider-agnostic abstraction layer** under `app/domains/chat/`:

| Module                   | Role                                                                                                                                           |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `file_search_base.py`    | `FileSearchProvider` ABC, shared models (`ThreadFileRecord`, `FileSearchCitation`, `FileSearchResponse`), Cosmos/in-memory persistence helpers |
| `file_search_foundry.py` | `FoundryFileSearchProvider` — current implementation using Azure AI Foundry vector stores                                                      |
| `file_search.py`         | Public facade: `get_file_search_provider()` factory + thin module-level wrappers consumed by API routes and tools                              |

**Flow:**

1. The frontend uploads supported document types to `POST /api/v1/threads/{threadId}/files`.
2. The request is routed through `file_search.py` to the active provider. The Foundry provider creates a per-thread vector store, uploads the file, and persists metadata in Cosmos (`thread_file_resources`).
3. The chat runtime sets per-request context (`thread_id`, `user_id`) via `request_context.py`, enabling the `search_uploaded_thread_files` tool to query only files from the active thread.
4. On thread deletion, the provider cleans up remote resources and the Cosmos record is removed.
5. **Adding a new provider:** Subclass `FileSearchProvider`, implement its five abstract methods, and register in `get_file_search_provider()`.

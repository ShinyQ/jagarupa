# Technology Stack

Last updated: 2026-07-08

This document outlines the specific technologies utilized to build the MII Template Dashboard and the rationale behind their selection.

## 1. Frontend Technologies

- **Framework:** **Next.js 16 (App Router)**. Chosen for its robust support of React Server Components (RSC), allowing heavy data-fetching logic to remain securely on the server, minimizing the JavaScript payload sent to the client.
- **UI Library:** **React 19** paired with **Tailwind CSS v4**.
- **Component Primitives:** **Radix UI** (via `shadcn/ui` style patterns). This ensures all interactive elements (dropdowns, dialogs, accordions) are highly accessible (WAI-ARIA compliant) and fully customizable without fighting default browser styles.
- **AI UI Integration:** **`assistant-ui`**. A specialized React library tailored for building conversational AI interfaces. It natively handles streaming data, rendering markdown, syntax-highlighting code blocks, and parsing Mermaid diagrams emitted by the backend.
- **Data Visualization:** **Recharts**. Wrapped in thin, theme-aware components under `components/charts/` (colors from `--chart-*` tokens, `sr-only` data-table fallbacks) and lazy-loaded via `components/charts/lazy.tsx` to keep it out of the initial bundle.
- **Runtime & Package Management:** **Bun 1.3+**. Selected for its massive speed advantages in dependency installation and local script execution compared to standard Node/npm.

## 2. Backend Technologies (`services/api`)

- **Language:** **Python 3.11+**. The undisputed standard language for AI, Data Science, and Machine Learning orchestration.
- **Framework:** **FastAPI**. Chosen for its incredible performance, native asynchronous support, and automatic generation of OpenAPI schemas (Swagger). It is perfectly suited for managing the long-lived HTTP connections required for SSE (Server-Sent Events) chat streaming.
- **AI Orchestration:** **Microsoft Agent Framework**. A powerful abstraction layer that allows the backend to define agents declaratively (YAML) and switch seamlessly between major LLM providers (Azure OpenAI, Azure AI Foundry, Anthropic, AWS Bedrock) without rewriting orchestration logic.
- **Environment Management:** **uv**. An ultra-fast Python package installer and resolver, completely replacing `pip` and `virtualenv` workflows for maximum development velocity.
- **Linting & Formatting:** **Ruff**. A Rust-based linter that replaces Flake8, Black, and isort, executing checks in milliseconds.

## 3. Data & Storage Infrastructure

- **Persistent Storage:** **Azure Cosmos DB**. A globally distributed, NoSQL database. It is utilized by the backend to permanently store User-to-Assistant conversational turns (`chat_history`), thread metadata (`thread_metadata`), thread file resources (`thread_file_resources`), user-managed agent definitions (`agent_definitions`), per-turn usage telemetry (`chat_usage`), and the user directory (`user_directory`).
- **Ephemeral Storage:** **Browser `localStorage`**. The Next.js frontend aggressively caches chat history here to provide a "zero-latency" visual experience upon page reload, asynchronously hydrating from Cosmos DB in the background.

## 4. Architecture Artifacts

- **BFF Route Handlers:** `app/api/v1/*/route.ts`. Next.js Route Handlers that safely tunnel browser requests to the Python backend, injecting identity headers via `internalFetch`.
- **Server Actions:** Strictly typed mutation endpoints defined via Next.js `use server` directives.

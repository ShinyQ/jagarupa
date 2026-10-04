# Technology Stack

Last updated: 2026-09-30

## 1. Web

- **Framework:** Next.js 16 (App Router) with React 19 Server Components; Server Actions for page data, thin Route Handlers only where a URL is required.
- **Styling and primitives:** Tailwind CSS v4, Radix UI (shadcn-style `components/ui/`), `lucide-react` icons (1.75 stroke), JagaRupa design language Terakota v2 pure flat tokens (see [brand-guidelines.md](brand-guidelines.md)). Fonts via `next/font/google`: Bricolage Grotesque (display), Onest (UI), JetBrains Mono (IDs).
- **i18n:** `next-intl` with `messages/id.json` (default) and `messages/en.json`; `eslint-plugin-i18next` (`no-literal-string`) in lint.
- **PWA:** `app/manifest.ts`, `public/sw.js`, offline page.
- **Api types:** `openapi-typescript` generates `lib/api-client/generated/schema.d.ts` from the frozen snapshot (`bun run gen:api`).
- **Auth to the api:** `@azure/identity` (`DefaultAzureCredential`) for the web caller token; OpenTelemetry API for spans.
- **Charts:** Recharts behind theme-aware wrappers in `components/charts/` (kept in the design system).
- **Tooling:** Bun 1.3+, ESLint, Prettier, Playwright (`e2e/`, against `dev` only).

## 2. Api (`services/api`)

- **Language and framework:** Python 3.11+, FastAPI, pydantic-settings.
- **Streaming:** `sse-starlette` for resumable run event streams.
- **Azure:** `azure-cosmos`, `azure-identity`, `azure-storage-blob` (keyless), `azure-monitor-opentelemetry`.
- **Security and contracts:** `PyJWT[crypto]` (caller token verification), `jsonschema` (event schema checks), `pyyaml` (platform config).
- **Agent Framework:** `agent-framework-core` and `agent-framework-foundry` pinned for feature 006; not used yet.
- **Tooling:** uv, Ruff, pytest (+ pytest-asyncio, httpx).

## 3. Data

- **Azure Cosmos DB NoSQL serverless**, database `jr`: `tenants`, `users`, `runs`, `events` (TTL 7 days), `usage_ledger`, `audit`. Partition keys start at `/tenantId` (events by `/runId`).
- **Azure Blob Storage** with tenant-prefixed paths and short user delegation SAS.
- No browser `localStorage` persistence of domain data.

## 4. Hosting

Azure Container Apps (`ca-jr-web`, `ca-jr-api`) in Indonesia Central, provisioned by feature 002 with azd and Bicep. Names and settings: `docs/deployment/00-conventions.md`.

# Development Guide

Last updated: 2026-09-30

Local setup, daily commands, tests, contracts and CI for JagaRupa feature 001.

## 1. Prerequisites

- **Bun 1.3+** (web) and **Node 22** (check scripts under `scripts/`).
- **Python 3.11+** and **uv** (api).
- **Azure CLI** signed in (`az login`): there is no mock mode. Local runs use the real `dev` Cosmos DB and your Entra identity (`DefaultAzureCredential`) until feature 002 provisions everything; get values with `azd env get-values`. Names come from `docs/deployment/00-conventions.md`.

## 2. Api (FastAPI)

```bash
cd services/api
uv sync
cp .env.example .env        # fill AZURE_COSMOS_ENDPOINT, AZURE_TENANT_ID, API_AUDIENCE, API_TRUSTED_CALLER_OIDS (add your own oid), SELLER_ALLOWLIST
uv run python -m scripts.seed_demo_tenants   # idempotent: t-umkm-busari (plan demo, 200 credits) + u-demo
uv run uvicorn main:app --reload --port 8000
```

The api refuses to start without Cosmos and caller-trust settings. Swagger UI is at `http://127.0.0.1:8000/docs` outside production (calls need a caller token and `X-JR-*` headers). `uv run python -m scripts.sync_cosmos --dry-run` checks the expected container layout.

## 3. Web (Next.js)

```bash
bun install
cp .env.example .env.local  # INTERNAL_API_URL, API_AUDIENCE, AUTH_SESSION_SECRET, ENTRA_* (optional)
bun run dev
```

Open `http://localhost:3000` (redirects to `/app`, then `/login`). Email + password login works for the seeded accounts (`seller@jagarupa.dev`, `ops@jagarupa.dev`; run `uv run python -m scripts.seed_password_users` once, see `docs/deployment/05-deployment-runbook.md` section C) when `PASSWORD_LOGIN_ENABLED` is on in both apps (default on in local development). Demo login works when `DEMO_LOGIN_ENABLED` is on in both apps and the demo tenant is seeded. Entra ID sign-in needs the `ENTRA_*` settings and your email in the api `SELLER_ALLOWLIST`. The web acquires the api caller token with your `az login` identity for `API_AUDIENCE`.

UI copy goes into `messages/id.json` and `messages/en.json` (same keys). ESLint `i18next/no-literal-string` rejects literal JSX text in `app/` and `components/` (except `components/ui/`).

## 4. Checks (same as CI)

**Web:**

```bash
bun run typecheck
bun run lint
bun run test:unit                  # web unit tests (bun test ./lib)
bun run build
node scripts/check-i18n.mjs             # key parity id/en, every error code under errors.*, no em dashes
node scripts/lint-mcp-schemas.mjs       # contracts/mcp: no anyOf, oneOf, allOf
node --test scripts/lint-mcp-schemas.test.mjs
bash scripts/check-no-em-dash.sh        # app, components, lib, messages, services/api/app, docs, specs, contracts, .agent/docs
node scripts/check-seller-bundle.mjs    # after build: seller first-load JS at most 200 KB gzip
```

`bun run build` runs `scripts/check-no-stub-todos.mjs` first (prebuild).

**Api:**

```bash
cd services/api
uv run ruff check .
uv run pytest -q                        # contract, tenancy, runs, credits, queue; no Azure
JR_LIVE_TESTS=1 uv run pytest -q -m live   # against dev Cosmos (after 002)
```

## 5. Contracts

- After changing the api surface: `cd services/api && uv run python -m scripts.export_openapi` (writes `contracts/openapi/api.snapshot.json`), then `bun run gen:api` (writes `lib/api-client/generated/schema.d.ts`). Commit both; `tests/contract/test_openapi_snapshot.py` fails on drift.
- New run event types are additive within `v: 1`: enum entry, `if/then` block and one example in `contracts/events/`. Schemas stay flat (no `anyOf`, `oneOf`, `allOf`). See `contracts/README.md`.
- New error codes go to `app/core/errors.py`, `specs/001-platform-foundation/contracts/error-codes.md` and both message files.

## 6. CI and Deployment

`.github/workflows/ci.yml` runs on every PR and push to main with no cloud credentials:

- **frontend**: install, em-dash check, i18n parity, MCP lint (+ its test), typecheck, lint, build, seller bundle budget.
- **api**: `uv sync --frozen`, ruff, `pytest tests/contract tests/tenancy tests/runs tests/credits tests/queue` with `JR_EXPORT_OPENAPI=1`.

Feature 002 adds the `mcp`, `infra` (Bicep, shellcheck, hadolint, actionlint, conventions, hook tests, gitleaks), `workflow-guard` and `ci-gate` jobs; `ci-gate` is the single required check. Deployment is `.github/workflows/deploy.yml` (azd to Azure Container Apps, OIDC, environment `dev`) on push to `main` or manual dispatch; the inherited `cd.yml` and App Service scripts are gone. Local azd flow: `infra/README.md` and [azure-deployment.md](azure-deployment.md). Playwright specs in `e2e/` (demo login, short self-test run) run against `dev` after each deploy, or by hand: `E2E_BASE_URL=<web url> bun run test:e2e`.

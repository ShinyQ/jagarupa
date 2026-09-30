# Azure Deployment Guide (inherited template, superseded)

Last updated: 2026-09-30

> **Superseded.** This page describes the removed MII Template Dashboard deployment (App Service plans, `cosmos-mii-dashboard-ai`, database `ai-me-chat` with chat, thread, agent and usage containers, key-based settings, chat smoke checks). None of that matches JagaRupa after feature 001: automatic deploys are disabled (`.github/workflows/cd.yml` is manual-only) and deployment moves to feature 002 (`specs/002-infra-deploy`): Azure Container Apps (`ca-jr-web`, `ca-jr-api`) via azd and Bicep in `RG-RnD-JagaRupa`, Cosmos db `jr` (`tenants`, `users`, `runs`, `events`, `usage_ledger`, `audit`), keyless managed identity. Use `docs/deployment/00-conventions.md` (including "Platform app settings (feature 001)") and `docs/deployment/*` as the source of truth. The content below is kept only as a reference for the inherited `infra/` folder until 002 replaces it.

This guide covers the Azure resources needed to run the dashboard with chat persistence.

## Recommended path: Bicep (Infrastructure as Code)

The full stack is described as code under `infra/` and is the recommended way to provision:

```text
infra/
├── bicep/
│   ├── main.bicep            # subscription-scoped; creates the RG + wires modules
│   ├── main.bicepparam       # concrete parameter values (regions, names, model)
│   └── modules/
│       ├── appservice.bicep  # Separate Linux B2 plans: frontend (Node 20), backend (Python 3.11)
│       ├── cosmos.bicep      # serverless Cosmos account + db + 6 containers
│       └── openai.bicep      # Azure OpenAI account + model deployment
└── scripts/
    ├── deploy.sh             # wrapper: validate | what-if | create
    ├── deploy-frontend.sh    # ZIP-deploy Next.js standalone
    └── deploy-backend.sh     # ZIP-deploy FastAPI (uv → requirements.txt, Oryx build)
```

What it provisions (defaults in `main.bicepparam`):

- Resource group `RG-MII-Dashboard-AI` in `indonesiacentral`.
- Separate Linux B2 App Service plans, `asp-mii-dashboard-ai` (frontend) and
  `asp-mii-dashboard-ai-be` (backend), hosting `mii-dashboard-ai` and
  `mii-dashboard-ai-be` respectively.
- Cosmos DB `cosmos-mii-dashboard-ai` (serverless) → database `ai-me-chat` with
  six containers: `chat_history` (`/conversationId`), `thread_metadata` (`/userId`),
  `thread_file_resources` (`/threadId`), `agent_definitions` (`/name`),
  `chat_usage` (`/userId`), and `user_directory` (`/id`).
- Azure OpenAI `oai-mii-dashboard-ai` in `southeastasia` with a `gpt-6-luna`
  deployment (version `2026-09-22`, GlobalStandard, capacity 10). **Region note:**
  Azure OpenAI is not offered in `indonesiacentral`, so the OpenAI account is
  provisioned in `southeastasia` while the apps + Cosmos stay in
  `indonesiacentral`. **Model note:** `gpt-6-luna` is a reasoning model; the
  backend sends `reasoning={"effort": MODEL_REASONING_EFFORT}` (Bicep param
  `modelReasoningEffort`, default `high`). Change the model via
  `openAiModelName` / `openAiModelVersion` / `openAiDeploymentSku` in
  `main.bicepparam`; use `gpt-6-sol` with effort `medium` for heavier workloads.

Managed identity is the default (`useManagedIdentity=true`). The backend receives
a system-assigned identity with Cosmos DB Built-in Data Contributor and Cognitive
Services OpenAI User roles. Cosmos local authentication is disabled in that mode.
Only when `useManagedIdentity=false` does Bicep call `listKeys()` and inject
`AZURE_OPENAI_API_KEY` and `COSMOS_DB_KEY` into backend app settings.

Key deployment parameters include `backendPlanName` for the independently scaled
backend plan and `useManagedIdentity` for selecting RBAC or key authentication.

### Provision + deploy

```bash
# 1. Provision infrastructure (creates the RG and all resources)
./infra/scripts/deploy.sh validate     # optional: validate template
./infra/scripts/deploy.sh what-if      # optional: preview changes
./infra/scripts/deploy.sh create       # provision (billable)

# 2. Deploy application code (app settings already set by Bicep)
./infra/scripts/deploy-frontend.sh    # builds Next.js standalone, zip-deploys
./infra/scripts/deploy-backend.sh     # exports requirements.txt from uv, zip-deploys (Oryx build)
```

The frontend requires `output: "standalone"` in `next.config.ts` (already set).

## Required Azure resources

1. Web app host for Next.js (or containerized equivalent)
2. Web app host for FastAPI service
3. Azure OpenAI / Foundry model endpoint
4. Azure Cosmos DB account

## Cosmos setup for chat sync

Create database and containers (or let startup bootstrap create them):

- Database: `ai-me-chat` (or your configured name)
- Container: `chat_history` with partition key `/conversationId`
- Container: `thread_metadata` with partition key `/userId`
- Container: `thread_file_resources` with partition key `/threadId`
- Container: `agent_definitions` with partition key `/name`
- Container: `chat_usage` with partition key `/userId`
- Container: `user_directory` with partition key `/id`

The backend also supports idempotent provisioning/reconciliation:

```bash
cd services/api
uv run python -m scripts.sync_cosmos
```

## Provisioning AI Resources via Azure CLI

### Azure OpenAI

```bash
# Create Cognitive Services account for OpenAI
az cognitiveservices account create \
  --name "my-openai-resource" \
  --resource-group "my-resource-group" \
  --location "eastus" \
  --kind "OpenAI" \
  --sku "S0"

# Deploy a model
az cognitiveservices account deployment create \
  --name "my-openai-resource" \
  --resource-group "my-resource-group" \
  --deployment-name "gpt-6-luna" \
  --model-name "gpt-6-luna" \
  --model-version "2026-09-22" \
  --model-format "OpenAI" \
  --sku-name "GlobalStandard" \
  --sku-capacity 10
```

### Azure AI Foundry

```bash
# Create Azure AI Hub
az cognitiveservices account create \
  --name "my-ai-hub" \
  --resource-group "my-resource-group" \
  --location "eastus2" \
  --kind "AIServices" \
  --sku "S0"

# Create a project and deploy a model (via AI Studio portal or Azure CLI extension)
```

## App configuration

### Frontend app settings

- `INTERNAL_API_URL` (private URL to FastAPI)
- `AUTH_SESSION_SECRET` (HMAC key for session cookies; required in production)
- `NEXT_PUBLIC_APP_URL` (public URL of the frontend, e.g. `https://mii-dashboard-ai.azurewebsites.net`)
- `ENTRA_TENANT_ID` (Azure AD tenant)
- `ENTRA_CLIENT_ID` (Azure AD app registration client ID)
- `ENTRA_CLIENT_SECRET` (Azure AD app registration client secret)
- `ENTRA_REDIRECT_URI` (must match what is registered in Azure AD, e.g. `https://mii-dashboard-ai.azurewebsites.net/api/auth/callback/azure-ad`)

### Backend app settings

- Provider/model variables (`DEFAULT_PROVIDER`, keys, model/deployment; Bicep sets `DEFAULT_MODEL` / `AZURE_OPENAI_MODEL` to `gpt-6-luna`)
- `MODEL_REASONING_EFFORT` (`minimal` | `low` | `medium` | `high`; Bicep default `high`, unset for non-reasoning models such as `model-router`)
- `COSMOS_DB_URL`
- `COSMOS_DB_PRIMARY_KEY` (or `COSMOS_DB_KEY`)
- `COSMOS_DB_DATABASE_NAME` (or `COSMOS_DB_DATABASE`)
- `COSMOS_DB_CONTAINER_NAME` (or `COSMOS_CHAT_CONTAINER`)
- `COSMOS_THREADS_CONTAINER`
- `COSMOS_THREAD_FILES_CONTAINER`
- `COSMOS_AGENTS_CONTAINER` (default `agent_definitions`)
- `COSMOS_USAGE_CONTAINER` (default `chat_usage`)
- `COSMOS_USERS_CONTAINER` (default `user_directory`)
- `PARTITION_KEY_PATH` (default `/conversationId`)
- `SKIP_DATABASE` (`false` in production)
- `FILE_SEARCH_ENABLED` (`true` to enable thread file search)
- `AZURE_AI_FOUNDRY_PROJECT_ENDPOINT`
- `AZURE_AI_FOUNDRY_MODEL_DEPLOYMENT_NAME`
- `AZURE_AI_FOUNDRY_API_KEY` (or managed identity mode)

## Continuous deployment

`.github/workflows/cd.yml` mirrors the two deploy scripts in GitHub Actions: push to `main` deploys only the changed app (`services/api/**` = backend, everything else except docs = frontend); `workflow_dispatch` takes `all` / `frontend` / `backend`. Auth is via App Service publish profiles in the repo secrets `AZURE_WEBAPP_PUBLISH_PROFILE_FRONTEND` and `AZURE_WEBAPP_PUBLISH_PROFILE_BACKEND` (SCM basic auth must be enabled). `NEXT_PUBLIC_APP_NAME` comes from the repo variable of the same name. After deploy the job polls `/login` (frontend) and `/health` (backend) until HTTP 200. Rotate a profile with:

```bash
az webapp deployment list-publishing-profiles -g RG-MII-Dashboard-AI -n mii-dashboard-ai --xml \
  | gh secret set AZURE_WEBAPP_PUBLISH_PROFILE_FRONTEND
```

## Deployment notes

- Keep frontend and backend configuration independent.
- Restrict backend ingress to trusted callers when possible.
- Ensure `INTERNAL_API_URL` resolves privately from frontend host.
- Validate CORS origins on backend for allowed frontend domains.

## Smoke test checklist

1. Login succeeds.
2. `/chat` streams responses.
3. New thread appears after refresh.
4. Pinned/unpinned state persists.
5. Message history rehydrates for existing thread.
6. File upload in chat appears in thread files bar and reaches `ready` state.

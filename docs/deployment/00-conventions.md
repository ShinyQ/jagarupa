# 00. Deployment conventions (shared source of truth)

> **Descoped 2026-09-30:** banking / enterprise removed, see [constitution v2.0.0](../../.specify/memory/constitution.md). This file is updated for UMKM only (no bank tenant, no `image-sunburst`, borderline judge escalation only, Foundry IQ only for the shared UMKM playbook).

All deployment docs in this folder MUST use the names, regions and settings below. Product name: **JagaRupa** (chosen by the user on 2026-09-29; professional trademark check still pending), resource prefix `jr`. The former working name "BrandForge" / `bf` is retired. To rename again, change `namePrefix` only.

## Parameters
| Param | Example | Notes |
|---|---|---|
| `namePrefix` | `jr` | Change only if the product is renamed again (was `bf` for the former working name BrandForge) |
| `environmentName` (azd) | `dev`, `demo`, `pilot` | `AZURE_ENV_NAME` |
| `resourceToken` | `uniqueString(subscription().id, environmentName)` | Suffix for globally unique names |
| `locationApp` | `indonesiacentral` | Tier 1: app + data |
| `locationAi` | `eastus2` | Tier 2: Foundry, models, Content Safety, evals |
| `locationVision` | `eastus` | Tier 2: Vision multimodal embeddings + Read OCR |
| `locationSearch` | `swedencentral` | Tier 3: AI Search + Foundry IQ |

Placement source: [21-region-placement](../research/technical/21-region-placement.md) (approved by the user on 2026-09-29).

## Resource inventory
One resource group **`RG-RnD-JagaRupa`** (created 2026-09-30 with the user's `az` login) in `indonesiacentral` on subscription **`IUR-AI-ML-9K`** (`c0f8e8db-df85-4636-89a4-6f7f749a9791`, tenant `4d237fc5-b1dd-42ef-a9e2-64887cb44b21`). Resources inside may live in other regions. RG tags: `app=jr`, `env=dev`, `costCenter=RnD`, `owner=kurniadi.ahmad`.

- Hackathon runs a **single environment `dev`** in this RG (the former `demo` environment is folded into it). The CI/CD identity also lives here (no separate `rg-jr-cicd`).
- azd: `AZURE_SUBSCRIPTION_ID=c0f8e8db-df85-4636-89a4-6f7f749a9791`, `AZURE_RESOURCE_GROUP=RG-RnD-JagaRupa`, `AZURE_LOCATION=indonesiacentral`, `AZURE_ENV_NAME=dev`. Bicep deploys at **resource-group scope** into the existing RG (`targetScope = 'resourceGroup'`; the RG is not created by Bicep). This overrides the subscription-scope `main.bicep` sketch in [03](03-infrastructure-as-code.md).
- A future pilot uses a separate RG (`rg-jr-pilot`).

| Resource | Name | Region | SKU / config |
|---|---|---|---|
| Log Analytics | `log-jr-{env}` | indonesiacentral | PerGB2018, 30 days |
| Application Insights | `appi-jr-{env}` | indonesiacentral | Workspace-based |
| Container Registry | `crjr{env}{token}` | indonesiacentral | Basic |
| Container Apps environment | `cae-jr-{env}` | indonesiacentral | Workload profiles, Consumption |
| Container App: web (Next.js) | `ca-jr-web` | indonesiacentral | 0.5 vCPU / 1 Gi, min 1 |
| Container App: api (FastAPI + Agent Framework workflow, SSE) | `ca-jr-api` | indonesiacentral | 1 vCPU / 2 Gi, min 1, max 1 (in-memory run registry) |
| Container App: mcp (MCP SDK v2 server) | `ca-jr-mcp` | indonesiacentral | 0.5 vCPU / 1 Gi, min 1, EXTERNAL ingress (Foundry Agent Service must reach it) protected by `x-api-key` header; pilot moves to Entra/APIM |
| Storage account | `stjr{env}{token}` | indonesiacentral | StorageV2, ZRS, no shared key; containers: `originals`, `library`, `assets`, `brandkits` (004 kit files and `brandbook.{id,en}.md`; there is no `brandbooks` container), `playbooks` (UMKM playbook source for Foundry IQ), `raw-generations` (C2PA-signed originals), `cutouts` (segmented product PNGs) |
| Cosmos DB (NoSQL) | `cosmos-jr-{env}` | indonesiacentral | Serverless, local auth disabled; db `jr`; containers `tenants` (pk `/tenantId`: tenant + membership docs), `users` (pk `/userId`), `runs`, `usage_ledger` (credit balance + entries), `audit` (hierarchical pk `/tenantId,/id`), `events` (SSE run events for resumable streams, TTL 7 days, pk `/runId`), `assets` (003), `brands` (004: brand, kit versions, drafts, regulated profile), later `approvals` (hierarchical `/tenantId,/id`) |
| Key Vault | `kv-jr-{env}-{token5}` | indonesiacentral | RBAC mode, purge protection on for pilot |
| User-assigned identities | `id-jr-api`, `id-jr-mcp`, `id-jr-web` | indonesiacentral | One per app |
| Foundry resource (AIServices) | `ai-jr-eus2-{token}` | eastus2 | S0, custom subdomain, local auth disabled, project `proj-jr-{env}` |
| Vision (AIServices) | `ai-jr-eus-{token}` | eastus | S0, no project |
| AI Search | `srch-jr-{env}-{token}` | swedencentral | Basic, semantic ranker Free plan, RBAC auth |

## Model deployments
Decision (user, 2026-09-29): **GPT-6 family** for all chat, reasoning and vision roles; the **image model is user-selectable** per run with a tenant default. Details, capability matrix and costs: [22-model-selection](../research/technical/22-model-selection.md).

| Deployment | Model (version) | Resource | Type | Capacity proposal | Deploy by default |
|---|---|---|---|---|---|
| `chat` | `gpt-6-luna` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard (`textModelSku` switch to DataZoneStandard for pilot) | 200K TPM | Yes |
| `vision-judge` | `gpt-6-sol` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard | 150K TPM | Yes |
| `chat-fallback` | `gpt-6-sol` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard | 100K TPM | Yes (replaces `gpt-4.1`) |
| `kb-model` (new) | `gpt-5.6-luna` (2026-07-09) | `ai-jr-eus2-*` | GlobalStandard | 50K TPM | Yes (Foundry IQ KB `kb-umkm-playbook` points here instead of `chat`) |
| `embed` | `text-embedding-3-large` (1) | `ai-jr-eus2-*` | GlobalStandard | unchanged | Yes |
| `image-gpt2` (renamed from `image`) | `gpt-image-2` (2026-04-21) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min (raise after quota grant) | Yes |
| `image-flare` (new) | `gpt-image-2.5-flare` (2026-09-09) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `JR_DEPLOY_IMAGE_FLARE=true` |
| `image-sunburst` (new) | `gpt-image-2.5-sunburst` (2026-09-09) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | Removed by descope (enterprise engine); never deploy |
| `image-flux` (new) | `FLUX.2-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (15 RPM low tier) | `JR_DEPLOY_IMAGE_FLUX=true` |
| `image-kontext` (optional) | `FLUX.1-Kontext-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (6 RPM) | `false` |
| `image-mini` (optional) | `gpt-image-1-mini` (2025-10-06) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS) |
| `image-gpt15` (renamed from `image-fallback`) | `gpt-image-1.5` (2025-12-16) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS, retires 2026-12-16) |
| `image-mai` | `MAI-Image-2.6-Flash` (2026-07-31) | `ai-jr-eus-*` | GlobalStandard | 1 unit (6 RPM Tier 1) | `JR_DEPLOY_IMAGE_MAI=true` (renamed from `JR_DEPLOY_MAI_FALLBACK`) |

Removed: `gpt-5.4`, `gpt-5-mini`, `gpt-4.1`. Exception: Foundry IQ does not support GPT-6 as a KB model, so `kb-model` uses `gpt-5.6-luna`.

Role mapping and reasoning effort (user decision 2026-09-29: no `gpt-6-astra`; ceiling is `gpt-6-sol` at `high`; Luna always at `xhigh`):

| Deployment | Model | `reasoning_effort` | Roles |
|---|---|---|---|
| `chat` | `gpt-6-luna` | `xhigh` (all calls) | Brief, Copywriter, Brand Kit, captions, first-pass Guardian/Slop checks, `jr-playbook-agent` |
| `vision-judge` | `gpt-6-sol` | `high` (ceiling) | Final Guardian verdict, Slop escalation, eval judge |
| `chat-fallback` | `gpt-6-sol` | `high` | Fallback for `chat` on 429/5xx/timeout |
| `kb-model` | `gpt-5.6-luna` | n/a (Foundry IQ retrieval effort `low`) | Foundry IQ KB |

Judge escalation is borderline only (`JUDGE_BORDERLINE_MARGIN=8`); there is no `JUDGE_ESCALATION_MODE` setting and no always-escalate mode. Rules: never use `max` effort or `gpt-6-astra` anywhere (no `judge-premium` deployment). App settings `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`; the api rejects any configured effort above `high` for Sol. Reasoning tokens bill as output, so these settings raise text cost versus doc 22 section 2.2 (recomputed in [09](09-cost-and-teardown.md)).

Image engine selection: default `gpt-image-2` (`image-gpt2`). Hackathon shortlist: `gpt-image-2` (Standar, default), `gpt-image-2.5-flare` (fast), `FLUX.2-pro` (alternative style, needs Content Safety on every output: no built-in filter), `MAI-Image-2.6-Flash` (preview, opt-in). Key app settings: `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM` (the only allowlist), `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_ALLOW_PREVIEW_MODELS`, `IMAGE_AUTO_FALLBACK`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, `AOAI_DEPLOYMENT_KB_MODEL` (see 22 section 5.2). azd flags: `JR_IMAGE_MODEL_DEFAULT`, `JR_DEPLOY_IMAGE_FLARE`, `JR_DEPLOY_IMAGE_FLUX`, `JR_DEPLOY_IMAGE_KONTEXT`, `JR_DEPLOY_IMAGE_MINI`, `JR_DEPLOY_IMAGE_GPT15`, `JR_DEPLOY_IMAGE_MAI`, `JR_IMAGE_GPT2_CAPACITY`, `JR_CHAT_CAPACITY`, `JR_JUDGE_CAPACITY`.

`gpt-image-2` and `gpt-image-2.5-*` default quota about 5 requests/min each; request increases on day 0.

Foundry project connections: `jr-mcp` (MCP server), `jr-kb-playbook-mcp` (Foundry IQ UMKM playbook KB as MCP). Foundry prompt agent: `jr-playbook-agent` ("Tanya aturan", owned by spec 008) (on `chat`; if GPT-6 is not yet supported by Agent Service, point it at `kb-model`). Demo tenant: `t-umkm-busari` (UMKM hero, the only demo tenant). CI identity: `sp-jr-gh-{env}`.

Guardrail policy name: `jr-guardrail` (attached to every deployment; replicate to `ai-jr-eus-*` if `image-mai` is enabled; FLUX has no built-in filter so outputs always go through Content Safety image analysis). Blocklists: `jr-id-terms`, `jr-brand-banned`.

## Operations resources
| Resource | Name | Notes |
|---|---|---|
| Action group | `ag-jr-{env}` | Email/Teams for alerts (doc 08) |
| Workbook | `wb-jr-{env}` | Brand health + ops dashboard (doc 08) |
| Budget | `budget-jr-{env}` | Subscription or RG budget with 50/80/100% alerts (doc 09) |

Pilot network names (VNet, subnets, private endpoints, DNS zones) are defined in [11-security-hardening-for-pilot](11-security-hardening-for-pilot.md) and are not used in `dev`/`demo`.

## AI Search objects (in `srch-jr-*`)
- Index `assets-idx` (Smart Asset Library + approved assets, `tenantId` filter field)
- Knowledge source `ks-playbooks` (Blob `playbooks` container) and knowledge base `kb-umkm-playbook` (Foundry IQ, shared UMKM playbook only; no per-tenant brand-book KBs)

## Platform app settings (feature 001)
| Setting | App | Purpose |
|---|---|---|
| `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE=jr` | api | Keyless Cosmos access |
| `AZURE_STORAGE_BLOB_ENDPOINT` | api | Tenant-prefixed blobs, per-blob user delegation SAS (15 min) |
| `AZURE_TENANT_ID` | api | Entra tenant that issues the web caller token |
| `API_AUDIENCE` (`api://jr-api-{env}`) | web, api | Audience of the token `id-jr-web` acquires for every web to api call |
| `API_TRUSTED_CALLER_OIDS` | api | Object ids allowed to call the api (`id-jr-web`, developer oids in `dev`) |
| `SELLER_ALLOWLIST` | api | Emails and `@domain` entries that get a UMKM tenant on first Entra ID sign-in |
| `DEMO_LOGIN_ENABLED` | web, api | Demo login fallback (tenant `t-umkm-busari`); `false` for pilot |
| `RUN_GLOBAL_CONCURRENCY` (2) | api | Global run slots of the weighted fair queue |
| `RUN_STREAM_MAX_SECONDS` (200) | api | SSE self-close under the 240 s ingress cap |
| `AUTH_SESSION_SECRET` | web | Session cookie signing key (Key Vault reference) |
| `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REDIRECT_URI` (+ `ENTRA_CLIENT_SECRET` locally only; deployed apps use the managed-identity federated credential) | web | Seller sign-in (Entra ID workforce) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | web, api | OTel export (`jagarupa.*` attributes) |

## Conventions
- Auth: managed identity everywhere; no keys in app settings. Only exception: MCP API key header for the hackathon, stored in Key Vault as `mcp-api-key`.
- Tags on every resource: `azd-env-name`, `app=jr`, `owner`, `costCenter=hackathon`.
- Tooling: `azd`, Bicep with Azure Verified Modules (AVM), GitHub Actions with OIDC.
- Writing style: no em dashes.

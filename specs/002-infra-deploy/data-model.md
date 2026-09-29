# Data Model: Infrastructure and Delivery (dev)

This feature has no new application entities. Its "data" is configuration, the resource inventory and the seed records it writes. Authoritative names: `docs/deployment/00-conventions.md`. Contracts: [contracts/](contracts/).

## 1. Environment configuration (azd env values; GitHub `dev` environment variables in CD)

Schema: [contracts/environment.schema.json](contracts/environment.schema.json). Non-secret except the two generated secrets that live only in the local `.azure/dev/.env` and Key Vault.

| Group | Keys | Rules |
|---|---|---|
| Target | `AZURE_ENV_NAME=dev`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP=RG-RnD-JagaRupa`, `AZURE_TENANT_ID` | subscription must be `IUR-AI-ML-9K` (`c0f8e8db-...`) |
| Locations | `AZURE_LOCATION=indonesiacentral`, `AZURE_AI_LOCATION=eastus2`, `AZURE_VISION_LOCATION=eastus`, `AZURE_SEARCH_LOCATION=swedencentral` | free text, validated against policy in preflight |
| Owner and access | `JR_OWNER` (email), `JR_OPERATOR_OIDS` (comma list), `JR_CI_PRINCIPAL_ID`, `AZURE_PRINCIPAL_ID`, `AZURE_PRINCIPAL_TYPE` | `JR_OWNER` required |
| Models | `JR_TEXT_MODEL_SKU=GlobalStandard`, `JR_CHAT_CAPACITY=200`, `JR_JUDGE_CAPACITY=150`, `JR_FALLBACK_CAPACITY=100`, `JR_KB_CAPACITY=50`, `JR_EMBED_CAPACITY=100` | SKU in {GlobalStandard, DataZoneStandard} |
| Effort | `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`, `JUDGE_ESCALATION_MODE`, `JUDGE_BORDERLINE_MARGIN=8` | Luna exactly `xhigh`; Sol at most `high`; never `max` |
| Image engines | `JR_IMAGE_MODEL_DEFAULT=gpt-image-2`, `JR_IMAGE_GPT2_CAPACITY=5`, `JR_DEPLOY_IMAGE_{FLARE,FLUX}=true`, `JR_DEPLOY_IMAGE_{SUNBURST,KONTEXT,MINI,GPT15,MAI}=false`, `JR_IMAGE_ALLOW_PREVIEW=false` | default engine must be enabled |
| Identity (001) | `JR_MANAGE_ENTRA_APPS` (true locally, false in CD), `JR_API_APP_ID`, `JR_WEB_APP_CLIENT_ID`, `JR_FIRST_ADMIN_EMAIL`, `JR_SELLER_ALLOWLIST`, `JR_DEMO_LOGIN_ENABLED=true` | app ids required when `JR_MANAGE_ENTRA_APPS=false` |
| Ops | `JR_BUDGET_AMOUNT=150`, `JR_ALERT_TEAMS_WEBHOOK` (optional), `JR_RUN_GLOBAL_CONCURRENCY=2` | |
| Delivery | `JR_IMAGE_TAG`, `JR_REMOTE_BUILD=false` | tag = commit SHA in CD |
| Secrets (generated) | `JR_MCP_API_KEY`, `JR_AUTH_SESSION_SECRET` | never in GitHub; read back from Key Vault or generated (research R8) |

## 2. Resource inventory

Source of truth for the convention check: [contracts/resource-inventory.yaml](contracts/resource-inventory.yaml). Each entry: `{logicalId, namePattern, type, location, sku, requiredTags, module}`. Patterns use `{env}`, `{token}` (13 chars), `{token5}`.

## 3. Cosmos containers (database `jr`)

| Container | Partition key | TTL | Owner feature |
|---|---|---|---|
| `tenants` | `/tenantId` | none | 001 |
| `users` | `/userId` | none | 001 |
| `runs` | `/tenantId`, `/id` (hierarchical) | none | 001 |
| `events` | `/runId` | 604800 s | 001 |
| `usage_ledger` | `/tenantId`, `/id` | none | 001 |
| `audit` | `/tenantId`, `/id` | none | 001 |
| `brands` | `/tenantId`, `/id` | none | later (assumed key) |
| `assets` | `/tenantId`, `/id` | none | later (assumed key) |
| `approvals` | `/tenantId`, `/id` | none | later (assumed key) |

Indexing: default consistent policy; `events` excludes `/data/*` from indexing (payload never queried).

## 4. Blob containers (`stjrdev{token}`)

`originals`, `library`, `assets`, `brandkits`, `brandbooks`, `raw-generations`, `cutouts`; private access; CORS `GET, HEAD` from `https://ca-jr-web.<defaultDomain>` only. Per-enterprise containers `ent-<tenantId>` are created at runtime by the api (001 R6), which has Blob Data Contributor at account scope.

## 5. Model deployment

`{name, engineId?, model, version, format (OpenAI | Black Forest Labs | Microsoft), sku, capacity, rpm?, account (eus2 | eus), raiPolicy, enabled, preview}`. Text list fixed (00). Engine list: [contracts/image-engines.json](contracts/image-engines.json). Derived outputs: `IMAGE_MODELS_ENABLED`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, `IMAGE_MODEL_FALLBACK_ORDER` (enabled engines only, order preserved).

## 6. Role assignment

`{principal (id-jr-api | id-jr-mcp | id-jr-web | search | project | operator | pipeline), roleId, scope, principalType}`; name `guid(scope, principalId, roleId)`. Matrix: [contracts/role-matrix.md](contracts/role-matrix.md).

## 7. App registration

| Unique name | Purpose | Identifier / redirect | Credential | Managed by |
|---|---|---|---|---|
| `jr-api-dev` | api audience | `api://jr-api-dev`; Azure CLI pre-authorized | none (resource app) | Graph Bicep (Operator run) |
| `jr-web-dev` | workforce sign-in | `https://ca-jr-web.<defaultDomain>/api/auth/callback/azure-ad`, localhost | federated credential `mi-id-jr-web` | Graph Bicep (Operator run) |
| `sp-jr-gh-dev` | CD pipeline | n/a | federated credential `gh-env-dev` (`repo:ShinyQ/jagarupa:environment:dev`) | bootstrap script |
| External ID seller app | deferred | n/a | n/a | follow-up |

## 8. Secret

| Key Vault secret | Consumers (ACA secret name) | Rotation |
|---|---|---|
| `mcp-api-key` | `ca-jr-api` (`mcp-api-key` -> `MCP_API_KEY`), `ca-jr-mcp` (-> `MCP_API_KEYS`), Foundry connection `jr-mcp` | dual-key script; after the hackathon, then 90 days |
| `auth-session-secret` | `ca-jr-web` (-> `AUTH_SESSION_SECRET`) | rotating signs out all users; manual only |

## 9. Data-plane object

`{kind (blocklist | index | knowledgeSource | knowledgeBase | connection | seed), name, definitionFile, apiVersion, fallbackApiVersion?, owner (002 | later), idempotency (put | compare-write | upsert)}`. Step contract: [contracts/postprovision-step.schema.json](contracts/postprovision-step.schema.json).

| Object | Definition | Idempotency |
|---|---|---|
| `jr-id-terms`, `jr-brand-banned` items | `infra/data/blocklists/*.txt` | diff by item id (add, remove) |
| `assets-idx` | `infra/data/search/assets-idx.json` | PUT; field removal needs `--recreate-index` |
| `ks-brandbooks`, `kb-brand` | `infra/data/search/*.json` | PUT |
| `jr-mcp`, `jr-kb-brand-mcp`, App Insights connection | `infra/data/foundry/connections.json` | PUT |
| Seed | 001 `services/api/scripts/seed_demo_tenants.py` | create-if-absent (never overwrite balances, memberships, settings) |

## 10. Seed records (001 data model)

- Tenants `t-umkm-busari` (tier `umkm`, plan `demo`, `demo: true`, balance 200) and `t-bank-nusantara-prima` (tier `enterprise`, plan `demo`, `demo: true`, balance 1000), with `settings.imageEngineDefault=gpt-image-2`.
- User `u-demo`; memberships owner in Bu Sari, `marketing`+`compliance` in Nusantara Prima.
- Pending `admin` membership for `JR_FIRST_ADMIN_EMAIL` in `t-bank-nusantara-prima` (plus `pending_index` doc).
- `SELLER_ALLOWLIST` app setting from `JR_SELLER_ALLOWLIST` (not a Cosmos record).

## 11. Pipeline run (summary contract)

`{trigger, commit, servicesDeployed[], imageTags{}, provisioned (bool), previewUrl?, e2e {result, imageRunsUsed (0|1), reportArtifact}}` written to the job summary; see [contracts/workflows.md](contracts/workflows.md).

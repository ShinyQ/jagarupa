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
| `locationSearch` | `southeastasia` | Tier 3: AI Search + Foundry IQ. Changed from `swedencentral` on 2026-09-30: Basic creation there failed with `ResourcesForSkuUnavailable` (no capacity); Southeast Asia has semantic ranker, agentic retrieval and AI enrichment (Search region support page, checked 2026-09-30) and keeps data in APAC (user approved) |

Placement source: [21-region-placement](../research/technical/21-region-placement.md) (approved by the user on 2026-09-29).

## Resource inventory
One resource group **`RG-RnD-JagaRupa`** (created 2026-09-30 with the user's `az` login) in `indonesiacentral` on subscription **`IUR-AI-ML-9K`** (`c0f8e8db-df85-4636-89a4-6f7f749a9791`, tenant `4d237fc5-b1dd-42ef-a9e2-64887cb44b21`). Resources inside may live in other regions. RG tags: `app=jr`, `env=dev`, `costCenter=RnD`, `owner=kurniadi.ahmad`.

- Hackathon runs a **single environment `dev`** in this RG (the former `demo` environment is folded into it). The CI/CD identity also lives here (no separate `rg-jr-cicd`).
- azd: `AZURE_SUBSCRIPTION_ID=c0f8e8db-df85-4636-89a4-6f7f749a9791`, `AZURE_RESOURCE_GROUP=RG-RnD-JagaRupa`, `AZURE_LOCATION=indonesiacentral`, `AZURE_ENV_NAME=dev`. Bicep deploys at **resource-group scope** into the existing RG (`targetScope = 'resourceGroup'`; the RG is not created by Bicep). This overrides the subscription-scope `main.bicep` sketch in [03](03-infrastructure-as-code.md). As built (feature 002): [`infra/README.md`](../../infra/README.md).
- A future pilot uses a separate RG (`rg-jr-pilot`).

| Resource | Name | Region | SKU / config |
|---|---|---|---|
| Log Analytics | `log-jr-{env}` | indonesiacentral | PerGB2018, 30 days |
| Application Insights | `appi-jr-{env}` | indonesiacentral | Workspace-based |
| Container Registry | `crjr{env}{token}` | indonesiacentral | Basic |
| Container Apps environment | `cae-jr-{env}` | indonesiacentral | Workload profiles, Consumption |
| Container App: web (Next.js) | `ca-jr-web` | indonesiacentral | 0.5 vCPU / 1 Gi, min 1 |
| Container App: api (FastAPI + Agent Framework workflow, SSE) | `ca-jr-api` | indonesiacentral | 2 vCPU / 4 Gi (segmentation peaks above 1.8 GiB, issue #25), min 1, max 1 (in-memory run registry) |
| Container App: mcp (MCP SDK v2 server) | `ca-jr-mcp` | indonesiacentral | 0.5 vCPU / 1 Gi, min 1, max 1 on `dev` (011: exact in-memory rate limits), EXTERNAL ingress (Foundry Agent Service must reach it) protected by `x-api-key` header; pilot moves to Entra/APIM |
| Storage account | `stjr{env}{token}` | indonesiacentral | StorageV2, ZRS, no shared key; containers: `originals`, `library`, `assets` (009 composed files `runs/<runId>/composed/`, post-fixed masters `runs/<runId>/composed/masters/`, listing pack ZIPs `runs/<runId>/exports/`, platform halal mark `platform/marks/halal-bpjph.png`), `brandkits` (004 kit files and `brandbook.{id,en}.md`; there is no `brandbooks` container), `playbooks` (UMKM playbook source for Foundry IQ), `raw-generations` (C2PA-signed originals), `cutouts` (segmented product PNGs); blob CORS `GET, HEAD` from the web origin only |
| Cosmos DB (NoSQL) | `cosmos-jr-{env}` | indonesiacentral | Serverless, local auth disabled; db `jr`; containers `tenants` (pk `/tenantId`: tenant + membership docs), `users` (pk `/userId`), `runs`, `usage_ledger` (credit balance + entries) and `audit` (hierarchical pk `/tenantId,/id`), `events` (SSE run events for resumable streams, pk `/runId`, TTL 7 days, data excluded from indexing), `assets` (003), `brands` (004: brand, kit versions, drafts, regulated profile), `rules_packs` (008: immutable rules pack versions and the `_meta` publish sequence; platform packs in the reserved partition `_platform`, tenant packs under their tenant; no TTL), `approvals` (later; all hierarchical `/tenantId,/id`) |
| Key Vault | `kv-jr-{env}-{token5}` (keys mode: `kv-jr-{env}-{token5}-k`, access policies) | indonesiacentral | RBAC mode, purge protection on for pilot; secrets `mcp-api-key` (workflow key: api and mcp only) and `auth-session-secret` (web `AUTH_SESSION_SECRET`), both generated by the preprovision hook; 011: secrets `mcp-key-<tenantId>` (per-tenant MCP connection keys, created by post-provision step 34 or `infra/scripts/mcp-tenant-key.sh`; `mcp-key-t-umkm-busari` feeds the Foundry connection `jr-mcp`) and key `mcp-tenant-context-signer` (EC P-256, sign/verify, non-exportable; signs the tenant context token) |
| Cosmos DB (NoSQL) | `cosmos-jr-{env}` | indonesiacentral | Serverless, local auth disabled; db `jr`; containers `tenants` (pk `/tenantId`: tenant + membership docs), `users` (pk `/userId`), `runs`, `usage_ledger` (credit balance + entries) and `audit` (hierarchical pk `/tenantId,/id`), `events` (SSE run events for resumable streams, pk `/runId`, TTL 7 days, data excluded from indexing), `assets` (003), `brands` (004: brand, kit versions, drafts, regulated profile), `approvals` (later; all hierarchical `/tenantId,/id`) |
| Key Vault | `kv-jr-{env}-{token5}` | indonesiacentral | RBAC mode, purge protection on for pilot; secrets `mcp-api-key` (api, mcp, Foundry connection `jr-mcp`) and `auth-session-secret` (web `AUTH_SESSION_SECRET`), both generated by the preprovision hook |
| User-assigned identities | `id-jr-api`, `id-jr-mcp`, `id-jr-web` | indonesiacentral | One per app |
| Foundry resource (AIServices) | `ai-jr-eus2-{token}` | eastus2 | S0, custom subdomain, local auth disabled, project `proj-jr-{env}` |
| Vision (AIServices) | `ai-jr-eus-{token}` | eastus | S0, no project |
| AI Search | `srch-jr-{env}-{token}` | southeastasia (was swedencentral, see `locationSearch`) | Basic, semantic ranker Free plan, RBAC auth |
| App registration: api | `jr-api-{env}` | tenant | Identifier URI `api://jr-api-{env}` (`API_AUDIENCE`); created by Bicep (Microsoft Graph) when `JR_MANAGE_ENTRA_APPS=true` |
| App registration: web | `jr-web-{env}` | tenant | Seller sign-in (Entra ID workforce); no client secret, federated credential `mi-id-jr-web` trusts `id-jr-web` |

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
| `image-flare` (new) | `gpt-image-2.5-flare` (2026-09-08) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `JR_DEPLOY_IMAGE_FLARE=true` |
| `image-flux` (new) | `FLUX.2-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (15 RPM low tier) | `JR_DEPLOY_IMAGE_FLUX=true` |
| `image-kontext` (optional) | `FLUX.1-Kontext-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (6 RPM) | `false` |
| `image-mini` (optional) | `gpt-image-1-mini` (2025-10-06) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS) |
| `image-gpt15` (renamed from `image-fallback`) | `gpt-image-1.5` (2025-12-16) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS, retires 2026-12-16) |
| `image-mai` | `MAI-Image-2.6-Flash` (2026-07-31) | `ai-jr-eus-*` | GlobalStandard | 1 unit (6 RPM Tier 1) | `false` (opt in with `JR_DEPLOY_IMAGE_MAI=true`, renamed from `JR_DEPLOY_MAI_FALLBACK`; PREVIEW) |

Removed: `gpt-5.4`, `gpt-5-mini`, `gpt-4.1`. Exception: Foundry IQ does not support GPT-6 as a KB model, so `kb-model` uses `gpt-5.6-luna`.

Role mapping and reasoning effort (user decision 2026-09-29: no `gpt-6-astra`; ceiling is `gpt-6-sol` at `high`; Luna always at `xhigh`):

| Deployment | Model | `reasoning_effort` | Roles |
|---|---|---|---|
| `chat` | `gpt-6-luna` | `xhigh` (all calls) | Brief, Copywriter, Brand Kit, captions, first-pass Guardian/Slop checks, `jr-playbook-agent` |
| `vision-judge` | `gpt-6-sol` | `high` (ceiling) | Final Guardian verdict, Slop escalation, eval judge |
| `chat-fallback` | `gpt-6-sol` | `high` | Fallback for `chat` on 429/5xx/timeout |
| `kb-model` | `gpt-5.6-luna` | n/a (Foundry IQ retrieval effort `low`) | Foundry IQ KB |

Judge escalation is borderline only (`JUDGE_BORDERLINE_MARGIN=8`); there is no `JUDGE_ESCALATION_MODE` setting and no always-escalate mode. Rules: never use `max` effort or `gpt-6-astra` anywhere (no `judge-premium` deployment). App settings `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`; the api rejects any configured effort above `high` for Sol. Reasoning tokens bill as output, so these settings raise text cost versus doc 22 section 2.2 (recomputed in [09](09-cost-and-teardown.md)).

Image engine ids equal the model names (`gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`; catalog `infra/contracts/image-engines.json`). Image engine selection: default `gpt-image-2` (`image-gpt2`). Hackathon shortlist: `gpt-image-2` (Standar, default), `gpt-image-2.5-flare` (fast), `FLUX.2-pro` (alternative style, needs Content Safety on every output: no built-in filter), `MAI-Image-2.6-Flash` (preview, opt-in). Key app settings: `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM` (the only allowlist), `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_ALLOW_PREVIEW_MODELS`, `IMAGE_AUTO_FALLBACK`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, `AOAI_DEPLOYMENT_KB_MODEL` (see 22 section 5.2). azd flags: `JR_IMAGE_MODEL_DEFAULT`, `JR_DEPLOY_IMAGE_FLARE`, `JR_DEPLOY_IMAGE_FLUX`, `JR_DEPLOY_IMAGE_KONTEXT`, `JR_DEPLOY_IMAGE_MINI`, `JR_DEPLOY_IMAGE_GPT15`, `JR_DEPLOY_IMAGE_MAI`, `JR_IMAGE_GPT2_CAPACITY`, `JR_CHAT_CAPACITY`, `JR_JUDGE_CAPACITY`.

`gpt-image-2` and `gpt-image-2.5-*` default quota about 5 requests/min each; request increases on day 0.

Foundry project connections: `jr-mcp` (MCP server; 011: custom key `x-api-key` = tenant key of `t-umkm-busari`, attached to `jr-playbook-agent` as MCP tool `jagarupa_campaigns`, read tools only, approval `always`), `jr-kb-playbook-mcp` (Foundry IQ UMKM playbook KB as MCP). Foundry prompt agent: `jr-playbook-agent` ("Tanya aturan", owned by spec 008) (on `chat`; if GPT-6 is not yet supported by Agent Service, point it at `kb-model`). Demo tenant: `t-umkm-busari` (UMKM hero, the only demo tenant). CI identity: `sp-jr-gh-{env}`.

Guardrail policy name: `jr-guardrail` (attached to every deployment; replicate to `ai-jr-eus-*` if `image-mai` is enabled; FLUX has no built-in filter so outputs always go through Content Safety image analysis). Blocklists: `jr-id-terms`, `jr-brand-banned`.

## Operations resources
| Resource | Name | Notes |
|---|---|---|
| Action group | `ag-jr-{env}` | Email/Teams for alerts (doc 08) |
| Workbook | `wb-jr-{env}` | Brand health + ops dashboard on `appi-jr-{env}` (doc 08 section 5; 013 final: parameters TimeRange, Tenant, Engine; linked from `/ops/health` via `OPS_WORKBOOK_URL`) |
| Budget | `budget-jr-{env}` | Subscription or RG budget with 50/80/100% alerts (doc 09) |
| Alert rules (016) | `alert-jr-{env}-a<n>-<name>` (per engine: `alert-jr-{env}-a16-image-429-engine-<engine>`) | Rules as data in `infra/monitoring/alert-rules.yaml` (A2, A9, A10, A14, A16 to A23), deployed by `infra/modules/ops/alerts.bicep` to `appi-jr-{env}` and routed to `ag-jr-{env}`; the 002 starter rules and the 011 MCP rules stay explicit in Bicep |
| Telemetry attribute registry (016) | `contracts/telemetry/telemetry-attributes.v1.yaml` | Canonical `jagarupa.*`, `image.*`, `gen_ai.*` names; alert and workbook queries use only these (deprecated aliases coalesced until 2026-11-15); no tier |
| Eval tenant and store (016) | tenant `t-jr-eval`; Cosmos `tenants` partition `_platform`; Blob `assets/platform/eval/` | Golden-set eval runs; `platform/eval/runs/` deleted after 365 days by a lifecycle rule |

Pilot network names (VNet, subnets, private endpoints, DNS zones) are defined in [11-security-hardening-for-pilot](11-security-hardening-for-pilot.md) and are not used in `dev`/`demo`.

## AI Search objects (in `srch-jr-*`)
- Index `assets-idx` (Smart Asset Library + approved assets, `tenantId` filter field)
- Knowledge source `ks-playbooks` (Blob `playbooks` container) and knowledge base `kb-umkm-playbook` (Foundry IQ, shared UMKM playbook only; no per-tenant brand-book KBs)

## UMKM playbook and `jr-playbook-agent` (feature 008)
- Post-provision step `infra/hooks/postprovision.d/55-umkm-playbook.py` (step id `55_umkm_playbook`, runs after the 002 core steps): uploads `infra/data/playbook/umkm/*.md` to `playbooks/umkm/` and `manifest.json` to `playbooks/umkm/manifest.json`, runs the `ks-playbooks` indexer until 0 failed items, verifies `kb-umkm-playbook` (extractive output, default effort `low`, retrieve defaults 30 s / 8 documents / 6,000 tokens), adds tool call and tool response controls to `jr-guardrail` (`infra/data/foundry/guardrails/jr-guardrail.json`), creates or updates `jr-playbook-agent` and runs the probe set (`infra/data/playbook/probes.yaml`). A missing 002 object is a named warning.
- Prompt agent `jr-playbook-agent`: instructions `infra/data/foundry/jr-playbook-agent.instructions.md`, model `chat` (fallback `kb-model` when Agent Service rejects GPT-6; the step writes `PLAYBOOK_AGENT_MODEL`), MCP tool server label `kb_umkm_playbook` through `jr-kb-playbook-mcp` (`knowledge_base_retrieve` only, approval `never`), guardrail `jr-guardrail`. Tools attached by other features (011 `jagarupa_campaigns`) are kept; the api refuses every approval request for them.
- Api settings: `PLAYBOOK_ENABLED` (default `true`), `PLAYBOOK_KB_NAME` (default `kb-umkm-playbook`; also read from `AZURE_SEARCH_KNOWLEDGE_BASE`), `PLAYBOOK_AGENT_NAME` (`jr-playbook-agent`), `PLAYBOOK_AGENT_MODEL` (`chat` or `kb-model`), plus the existing `AZURE_SEARCH_ENDPOINT`, `AZURE_STORAGE_BLOB_ENDPOINT` and `AZURE_AI_PROJECT_ENDPOINT`.

## Platform app settings (feature 001)
| Setting | App | Purpose |
|---|---|---|
| `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE=jr` | api | Keyless Cosmos access |
| `AZURE_STORAGE_BLOB_ENDPOINT` | api | Tenant-prefixed blobs, per-blob user delegation SAS (15 min) |
| `JR_AUTH_MODE` (`identity` or `keys`) | api | Data-plane auth factory `app/core/azure_auth.py`; `keys` only with `APP_ENV` dev, development or local (constitution XI v2.3.0); the per-blob read SAS is then signed with the account key (same scope and 15 min) |
| `AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY` | api | Keys mode only: Container App secrets from `listKeys()` (Azure) or a gitignored `services/api/.env` (local); never logged |
| `AZURE_TENANT_ID` | api | Entra tenant that issues the web caller token |
| `API_AUDIENCE` (`api://jr-api-{env}`) | web, api | Audience of the token `id-jr-web` acquires for every web to api call |
| `API_TRUSTED_CALLER_OIDS` | api | Object ids allowed to call the api (`id-jr-web`, developer oids in `dev`) |
| `SELLER_ALLOWLIST` | api | Emails and `@domain` entries that get a UMKM tenant on first Entra ID sign-in |
| `DEMO_LOGIN_ENABLED` | web, api | Demo login fallback (tenant `t-umkm-busari`); `false` for pilot |
| `PASSWORD_LOGIN_ENABLED` | web, api | Seeded email + password sign-in (001 FR-005a, dev and hackathon only); unset = on only for local development; `false` for pilot |
| `RUN_GLOBAL_CONCURRENCY` (2) | api | Global run slots of the weighted fair queue |
| `RUN_STREAM_MAX_SECONDS` (200) | api | SSE self-close under the 240 s ingress cap |
| `PLANNER_TICK_S` (0 = `planner.yaml`, 60) | api | Campaign planner dispatcher cadence (feature 014) |
| `PLANNER_GLOBAL_MAX_INFLIGHT` (0 = `planner.yaml`, 1) | api | Plan items in flight platform wide; keeps a run slot for interactive runs (014) |
| `PLANNER_DISPATCHER_ENABLED` (true) | api | Starts the in-process plan dispatcher and reminder job (single api replica) |
| `APP_ORIGINS` (`https://ca-jr-web.{cae domain}`) | web | Comma-separated origins accepted by the same-origin CSRF check (`lib/auth/request-security.ts`); local dev: `http://localhost:3000,http://127.0.0.1:3000` |
| `TRUST_PROXY` (`false` on `ca-jr-web`) | web | `true` reads the first `X-Forwarded-Proto` / `X-Forwarded-Host` value as the public origin; only for a proxy that overwrites those headers. Container Apps passes a client-supplied `X-Forwarded-Host` through, so `ca-jr-web` relies on `APP_ORIGINS` |
| UI language (`jr_locale` cookie, tenant `settings.locale`) | web, api | Default `en` (constitution v2.2.0, principle XII): sign-in page, new tenants and missing-key fallback; Bahasa `id` through the toggle. Generated seller copy stays Bahasa-first |
| `AUTH_SESSION_SECRET` | web | Session cookie signing key (Key Vault reference) |
| `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REDIRECT_URI`, `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` (client id of `id-jr-web`; `ENTRA_CLIENT_SECRET` only for a local developer registration) | web | Seller sign-in (Entra ID workforce plus demo login; no External ID) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | web, api | OTel export (`jagarupa.*` attributes) |

## Campaign library and MCP app settings (feature 011)
| Setting | App | Purpose |
|---|---|---|
| `MCP_TENANT_KEY_SECRETS` (`t-umkm-busari`) | mcp | Tenant ids with a connection key; secret name `mcp-key-<tenantId>`, read at runtime with `id-jr-mcp` |
| `MCP_SIGNER_KEY_ID` (`https://kv-jr-{env}-{token5}.vault.azure.net/keys/mcp-tenant-context-signer`, versionless) | api, mcp | Tenant context token signer (api signs, mcp and api verify) |
| `AZURE_KEY_VAULT_ENDPOINT` | api, mcp | Key Vault for the signer key and tenant keys |
| `INTERNAL_API_URL`, `API_AUDIENCE` | mcp | Internal tool hop `POST /internal/v1/tools/{tool}` with an `id-jr-mcp` token |
| `API_TOOL_CALLER_OIDS` | api | Object id of `id-jr-mcp`, the only caller of the internal tool routes |

## Eval and observability app settings (feature 016)
| Setting | App | Purpose |
|---|---|---|
| `EVAL_TENANT_ID` (`t-jr-eval`) | api | Dedicated platform eval tenant; never reachable from a seller or demo session |
| `EVAL_SCHEDULE_CRON` (`0 2 * * 1`), `EVAL_SCHEDULE_TZ` (`Asia/Jakarta`) | api | Weekly full eval run (in-process scheduler) |
| `EVAL_MAX_IMAGE_CALLS` (180), `EVAL_MAX_USD` (10), `EVAL_MAX_DURATION_S` (10800) | api | Hard budget caps per eval run |
| `EVAL_FOUNDRY_ENABLED` (`false`) | api | Optional Foundry evaluation submission |
| `EVAL_JUDGE_DEPLOYMENT` (`vision-judge`) | api | Independent eval judge (`gpt-6-sol`, effort `high`) |
| `EVAL_SENSITIVE_DATA` (`false`) | api | Opt the eval tenant into prompt and response capture in spans; off by default |
| `ENABLE_SENSITIVE_DATA` (`false`) | api | FR-039: prompts and responses never land in spans in `dev` (was `true` before 016) |
| `CODE_VERSION` | api | Git SHA of the image, baked at build time (`azure.yaml` build arg from `JR_IMAGE_TAG`); keys the post-deploy eval gate `eg-<sha>` |
| `LOG_ANALYTICS_WORKSPACE_ID` | api | Workspace (customer) id GUID of `log-jr-{env}` for the operator trace view (`id-jr-api` has Log Analytics Reader, row A14) |
| `APPLICATIONINSIGHTS_RESOURCE_ID` | api | ARM id of `appi-jr-{env}`, used only to build the Azure portal link of the operator trace view |
| `PLATFORM_OPS_ALLOWLIST` | web, api | 013 allowlist, 016 guard: comma-separated JagaRupa user ids (`u-` + base32 of sha256 of the Entra issuer and subject) of MII operators allowed into the operator area `/ops` (health, eval, studies, calibration, audit, traces) and `/api/v1/ops/*`; empty disables it. The web checks it only at Entra ID sign-in and sets `platformOps` in the signed session; the api re-checks the user id (case-insensitive, both tiers) on every operator call. Demo sessions never qualify. Not a secret (plain app setting, no Key Vault) |
| `OTEL_SERVICE_NAME` (`jr-web`, `jr-api`, `jr-mcp`) | web, api, mcp | `cloud_RoleName` in App Insights |

## Brand health app settings (feature 013)
| Setting | App | Purpose |
|---|---|---|
| `PLATFORM_OPS_ALLOWLIST` | web, api | Shared with 016, see the table above |
| `OPS_WORKBOOK_URL` | web | Portal link to `wb-jr-{env}` shown in the operator view. Bicep derives it from the workbook; post-provision step `70-ops-workbook-url.py` verifies the workbook and writes the value to the azd env |

The health metric definitions, value model and operator budget are config data in `services/api/config/{health_metrics,value_model,ops_budget}.yaml` (not app settings).

## azd environment values (feature 002)
| Value | Default | Purpose |
|---|---|---|
| `JR_OWNER` | required | `owner` tag, budget and alert email |
| `JR_SELLER_ALLOWLIST` | empty | Becomes the api `SELLER_ALLOWLIST` |
| `JR_OPERATOR_OIDS` | empty | Extra object ids added to `API_TRUSTED_CALLER_OIDS` (developers in `dev`) |
| `JR_MANAGE_ENTRA_APPS` | `true` | Create `jr-api-{env}` and `jr-web-{env}` in Bicep; `false` needs `JR_API_APP_ID` and `JR_WEB_APP_CLIENT_ID` |
| `JR_DEPLOY_ROLE_ASSIGNMENTS` | `false` | Gates every ARM role assignment (role matrix rows A, M, W, S, P, D). Off: an Owner runs `infra/scripts/grant-rbac.sh` from the `JR_ROLE_ASSIGNMENT_PLAN` output, or grants the operator Role Based Access Control Administrator on the RG and the flag is set to `true`. Cosmos SQL role assignments are always created |
| `JR_RBAC_READY` | `false` | Set `true` after an Owner ran `grant-rbac.sh`: apps get the registry and Key Vault references, Bicep does not create assignments |
| `JR_AUTH_MODE` | `identity` | Data-plane auth. `keys` is the dev-only exception of constitution XI v2.3.0 while the Owner RBAC grant (issue #30) is pending: ACR admin user, storage shared key, local auth on `ai-jr-eus2-*`, `ai-jr-eus-*` and `srch-jr-*` (`aadOrApiKey`), access-policy vault `kv-jr-{env}-{token5}-k` (a Contributor cannot switch the RBAC vault), keys read with `listKeys()` straight into `ca-jr-api` secrets (`AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY`), never outputs. Cosmos stays Entra ID. The UMKM playbook (Foundry IQ, `jr-playbook-agent`) is off in `keys`. Switch back: runbook Part E |
| `JR_GUARDRAIL_BLOCKLISTS_READY` | `false` | Set by post-provision after the first run; `jr-guardrail` then references `jr-id-terms` and `jr-brand-banned` in Bicep |
| `JR_MCP_KEY_TENANTS` | `t-umkm-busari` | 011: becomes `MCP_TENANT_KEY_SECRETS`; create a key with `mcp-tenant-key.sh create` before adding a tenant |
| `JR_MCP_TENANT_KEYS_READY` | `false` | 011: set by post-provision step 34 once every `mcp-key-<tenantId>` exists; Bicep then grants row M9 (id-jr-mcp Secrets User per secret) |
| `OPS_WORKBOOK_URL` | derived | 013: set by post-provision step 70; becomes `OPS_WORKBOOK_URL` on web. Set it by hand only to point at another workbook |
| `JR_BUDGET_AMOUNT` | `150` (USD) | Monthly `budget-jr-{env}` amount |
| `JR_BUDGET_START_DATE` | empty | First day of a month (`YYYY-MM-01`) for `budget-jr-{env}`; empty = current month. Budgets reject start date changes, so pin it once the budget exists (dev: `2026-09-01`, GitHub variable of the same name in CD) |
| `JR_DEMO_LOGIN_ENABLED` | `true` | Becomes `DEMO_LOGIN_ENABLED` on web and api |
| `JR_PASSWORD_LOGIN_ENABLED` | empty | Becomes `PASSWORD_LOGIN_ENABLED` on web and api; empty = `true` only for env `dev` |
| `JR_RUN_GLOBAL_CONCURRENCY` | `2` | Becomes `RUN_GLOBAL_CONCURRENCY` |
| `JR_PLATFORM_OPS_ALLOWLIST` | empty | 013 and 016: becomes `PLATFORM_OPS_ALLOWLIST` on web and api (operator area; GitHub variable of the same name in CD) |
| `JR_REMOTE_BUILD` | unset | `true` builds images in ACR (no local Docker) |
| `JR_MCP_API_KEY`, `JR_AUTH_SESSION_SECRET` | generated | Written to Key Vault by the preprovision hook; never printed |

Model and image flags are listed under Model deployments. The full schema is `infra/contracts/environment.schema.json`.

## Conventions
- Auth: managed identity everywhere; no keys in app settings and no key fallback when role assignments are pending. Dev-only exception (constitution XI v2.3.0): `JR_AUTH_MODE=keys` in env `dev` until issue #30 lands, keys only as Container App secrets, Key Vault secrets or a gitignored local `.env`. Other exception: MCP API key header for the hackathon, stored in Key Vault as `mcp-api-key` (workflow) and `mcp-key-<tenantId>` (011 per-tenant connection keys) (the web session signing key `auth-session-secret` is an app secret, not an Azure key).
- Tags on every resource: `azd-env-name`, `app=jr`, `owner`, `costCenter=hackathon`.
- Tooling: `azd`, Bicep with native resource types (feature 002 dropped the AVM registry modules for reliability), GitHub Actions with OIDC (`.github/workflows/deploy.yml`).
- Writing style: no em dashes.

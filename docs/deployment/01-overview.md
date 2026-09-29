# 01. Deployment overview

> Product: JagaRupa (resource prefix `jr`). All names, regions, SKUs and deployment names come from [00-conventions](00-conventions.md). If this document and 00 disagree, 00 wins. Researched 2026-09-29 against Microsoft Learn. Tags: **PREVIEW** (feature in preview), **UNVERIFIED** (not confirmed in docs or by a live test yet).

## 1. Purpose and audience

This folder tells an operator how to stand up, run and tear down JagaRupa on Azure: a UMKM-first agentic on-brand image studio built on Microsoft Foundry.

| Reader | What they need from this folder |
|---|---|
| Builder (hackathon team) | Prerequisites, `azd` flow, post-provision data-plane setup, smoke tests |
| Subscription admin / event organizer | Resource providers, regions, quotas, role assignments, policy exceptions |
| Pilot operator (bank or UMKM program) | Environment differences, identity model, data flows that leave Indonesia, cost levers |
| Reviewer / judge | One-page view of topology and how the agentic pieces connect |

Out of scope: application code design (see `research/technical/12` to `19`), business case, and legal advice on data residency.

## 2. Topology (4 regions)

One resource group `RG-RnD-JagaRupa` (metadata location `indonesiacentral`) holds every resource. Resources inside live in the region set by 4 parameters: `locationApp`, `locationAi`, `locationVision`, `locationSearch`. Placement rationale: [21-region-placement](../research/technical/21-region-placement.md).

```text
 UMKM owners (phone PWA)  /  bank marketing (desktop)
        | HTTPS (REST + resumable SSE)
        v
+=================== indonesiacentral  (locationApp: app + data) ====================+
|  Container Apps environment  cae-jr-{env}   (workload profiles, Consumption)      |
|                                                                                   |
|   ca-jr-web (Next.js)  --fetch/EventSource-->  ca-jr-api (FastAPI + Agent         |
|   id-jr-web                                   Framework workflow, SSE,            |
|                                               min 1 / max 1)  id-jr-api           |
|                                                   |  x-api-key (kv: mcp-api-key)  |
|                                                   v                               |
|                                               ca-jr-mcp (MCP SDK v2)  id-jr-mcp   |
|                                               EXTERNAL ingress + x-api-key <------+--- Foundry Agent Service (EUS2)
|                                                                                   |
|  crjr{env}{token} (ACR Basic)      kv-jr-{env}-{token5} (Key Vault, RBAC)          |
|  stjr{env}{token} (Blob ZRS): originals library assets brandkits brandbooks        |
|                               raw-generations cutouts                             |
|  cosmos-jr-{env} (NoSQL serverless) db jr: tenants brands assets runs approvals   |
|                               audit (pk /tenantId); events (pk /runId, TTL 7 d)   |
|  log-jr-{env} + appi-jr-{env} (OpenTelemetry traces, logs)                         |
+=======|=========================|===========================|=====================+
        | ~240 ms RTT             | ~237 ms RTT               | ~204 ms RTT
        v                         v                           v
+==== eastus2 (locationAi) ====+ += eastus (locationVision) =+ += swedencentral (locationSearch) =+
| ai-jr-eus2-{token}           | | ai-jr-eus-{token}         | | srch-jr-{env}-{token}           |
|  (AIServices S0, no keys)    | |  (AIServices S0, no       | |  (Basic, semantic ranker Free,  |
|  project proj-jr-{env}       | |   project)                | |   RBAC auth)                    |
|  deployments:                | |  Vision multimodal        | |  index assets-idx (tenantId)    |
|   chat         gpt-6-luna    | |   embeddings 4.0          | |  knowledge source ks-brandbooks |
|   vision-judge gpt-6-sol     | |  Read 4.0 OCR             | |  knowledge base kb-brand        |
|   chat-fallback gpt-6-sol    | |  image-mai (optional,     | |   (Foundry IQ)                  |
|   kb-model     gpt-5.6-luna  | |   PREVIEW) MAI-Image-2.6- | +-----|----------------|--------+
|   embed text-embedding-3-lg  | |   Flash, selectable       |       |  ~107 ms       | indexer reads
|  effort: Luna xhigh, Sol high| +---------------------------+       |                |
|   (never max effort)         |       ^ ~8 ms                       |                |
|  image engines (selectable   |-------+                             |                |
|   per run, tenant default):  |                                     |                |
|   image-gpt2  gpt-image-2 (*)|                                     |                |
|   image-flare    2.5-flare   |                                     |                |
|   image-flux     FLUX.2-pro  |                                     |                |
|   image-sunburst 2.5-sunburst|                                     |                |
|   image-kontext  Kontext-pro |                                     |                |
|   image-mini     image-1-mini|                                     |                |
|   image-gpt15    image-1.5   |                                     |                |
|   (* default; rest opt-in)   |                                     |                |
|  guardrail jr-guardrail      |<------------------------------------+  KB model +    | brandbooks
|  blocklists jr-id-terms,     |   (Search system identity)             embeddings    | container in
|   jr-brand-banned            |                                                      | indonesiacentral
|  Content Safety APIs, evals  |                                                      v
+------------------------------+
```

RTT values: Azure backbone P50 from [Azure network round-trip latency](https://learn.microsoft.com/azure/networking/azure-network-latency), as recorded in doc 21.

Why 4 regions (short form, details in doc 21):

| Region | Why it is used |
|---|---|
| `indonesiacentral` | Tier 1 default. Hosts every service that stores customer data at rest (except the Search index). Cannot host any Foundry / Cognitive Services account. |
| `eastus2` | Has GPT-6 (`gpt-6-luna`, `gpt-6-sol`, Global Standard and Data Zone US), `gpt-5.6-luna` (KB model), `gpt-image-2`, `FLUX.2-pro` and the other selectable image engines, embeddings, every Content Safety feature and the evaluation stack. East US has no `gpt-image-*`. ([22](../research/technical/22-model-selection.md)) |
| `eastus` | Azure Vision multimodal embeddings and Read OCR are not offered in East US 2. `MAI-Image-2.6-Flash` (optional image engine `image-mai`, **PREVIEW**) is also not in East US 2. |
| `swedencentral` | AI Search with semantic ranker and agentic retrieval (Foundry IQ). Indonesia Central lacks those features; East US and East US 2 block new Search services ("high demand"). ([Search regions](https://learn.microsoft.com/azure/search/search-region-support)) |

## 3. Resource inventory

Authoritative list: [00-conventions, Resource inventory](00-conventions.md#resource-inventory). Summary by role:

| Layer | Resources (from 00) | Region |
|---|---|---|
| Compute | `cae-jr-{env}`, `ca-jr-web`, `ca-jr-api`, `ca-jr-mcp`, `crjr{env}{token}` | indonesiacentral |
| Data | `stjr{env}{token}` (7 containers incl. `raw-generations`, `cutouts`), `cosmos-jr-{env}` (db `jr`, 7 containers incl. `events`) | indonesiacentral |
| Security | `kv-jr-{env}-{token5}`, `id-jr-api`, `id-jr-mcp`, `id-jr-web` | indonesiacentral |
| Observability | `log-jr-{env}`, `appi-jr-{env}` | indonesiacentral |
| AI (primary) | `ai-jr-eus2-{token}`, project `proj-jr-{env}`, deployments `chat` (`gpt-6-luna`, effort `xhigh`), `vision-judge` and `chat-fallback` (`gpt-6-sol`, effort `high` ceiling), `kb-model` (`gpt-5.6-luna`), `embed`, default image engine `image-gpt2` (`gpt-image-2`), optional image engines `image-flare`, `image-flux`, `image-sunburst`, `image-kontext`, `image-mini`, `image-gpt15`, guardrail `jr-guardrail`, blocklists `jr-id-terms`, `jr-brand-banned` | eastus2 |
| AI (vision) | `ai-jr-eus-{token}` (optional image engine `image-mai`, `MAI-Image-2.6-Flash`, **PREVIEW**) | eastus |
| Retrieval | `srch-jr-{env}-{token}`, index `assets-idx`, knowledge source `ks-brandbooks`, knowledge base `kb-brand` | swedencentral |

Every resource carries tags `azd-env-name`, `app=jr`, `owner`, `costCenter=hackathon`. Auth is managed identity everywhere; the only secret is `mcp-api-key` in Key Vault.

## 4. Request and data flows

Legend: IDC = indonesiacentral, EUS2 = eastus2, EUS = eastus, SWC = swedencentral. Every hop from `ca-jr-api` or `ca-jr-mcp` uses its user-assigned identity (`DefaultAzureCredential` with `AZURE_CLIENT_ID`). API paths below are the design defaults from docs 12, 17 and 18; the frozen OpenAPI contract is authoritative once it exists.

### 4.1 Upload a product photo (UMKM onboarding or library)

```text
browser --POST /api/uploads--> ca-jr-api (IDC)
   api: mint short-lived user delegation SAS (write, one blob)  --> browser
browser --PUT--> stjr.../originals/{tenantId}/{uploadId}.jpg     (IDC, bytes never leave IDC at rest)
browser --POST /api/uploads/{id}/complete--> api
   api --> Content Safety Analyze Image on ai-jr-eus2 (EUS2)     reject if harmful
   api --> Vision multimodal embeddings + Read OCR on ai-jr-eus (EUS)
   api --> Cosmos assets (IDC)                                   asset record, lineage
   api --> srch.../indexes/assets-idx (SWC)                      metadata, caption, OCR text, vectors, blob path only
```

Direct browser upload needs a Blob CORS rule for the `ca-jr-web` origin (set in Bicep). Uploading through `api` instead is acceptable for the hackathon (simpler, costs api CPU).

### 4.2 Run a campaign (Agent Framework workflow, resumable SSE)

```text
browser --POST /api/runs {brief, imageEngine}--> api  --> 202 {runId}; run doc in Cosmos runs
   imageEngine: user pick from the "Image engine" selector (default = tenant imageEngineDefault,
   else IMAGE_MODEL_DEFAULT = gpt-image-2), checked against the tier allowlist
   every progress event is appended to Cosmos events (pk /runId, monotonic seq, TTL 7 days)
   api starts a background workflow (new Workflow instance per run):
     brief            chat (gpt-6-luna)                     EUS2
     brand_knowledge  Cosmos brands (kit) + kb-brand retrieve SWC (kb-model gpt-5.6-luna + embed in EUS2)
     art_director     selected image engine generate/edit   EUS2 (image-mai: EUS)  -> raw-generations (IDC)
                      default image-gpt2 (gpt-image-2); FLUX outputs always pass Content Safety image analysis
                      throttled beyond wait budget -> next engine in IMAGE_MODEL_FALLBACK_ORDER (SSE image.engine_switched)
     brand_guardian   see 4.3 (loop max 3, UMKM max 2)
     copywriter       chat (gpt-6-luna), ID/EN              EUS2
     composer         Pillow in api (fonts, footer, AI label) -> MCP save_asset (4.4)
browser --GET /api/runs/{runId}/events (SSE, Last-Event-ID)--> api
   replays from Cosmos events after Last-Event-ID, then tails the in-memory queue
   15 s ping, server closes at ~200 s, browser reconnects and resumes
```

Why this shape: Container Apps HTTP ingress has a 240 s request timeout that cannot be changed on default ingress ([ingress overview](https://learn.microsoft.com/azure/container-apps/ingress-overview)); a run takes 1 to 4 minutes. `ca-jr-api` is pinned to `min 1 / max 1` because the run registry is in memory (00). Events persist in the Cosmos `events` container (00), so a reconnecting client never loses progress.

### 4.3 Brand Guardian loop

```text
draft image (raw-generations, IDC)
  -> product segmented once per run (rembg in api) -> cutouts (IDC)
  -> deterministic checks in api: palette (k-means, CIELAB), contrast, size, pHash/SSIM vs product
  -> Read OCR on ai-jr-eus (EUS): stray text, exact disclaimer strings
  -> first pass: chat (gpt-6-luna, EUS2) Guardian + Slop check, JSON verdict
  -> final verdict (or borderline first pass): vision-judge (gpt-6-sol, EUS2): JSON rubric verdict with rule ids
  -> pass            -> copywriter
  -> fail, attempt<3 -> art_director edit via the selected image engine (EUS2; masked edit if the engine
                        supports masks, else reference regeneration or composite-in-code), attempt+1
  -> fail, attempt=3 -> continue with status needs_review (human decides)
Each step emits an SSE event and an OpenTelemetry span to appi-jr-{env} (IDC).
```

All model deployments carry `jr-guardrail` (input + output filtering; replicated to `ai-jr-eus-*` when `image-mai` is enabled). FLUX engines have no built-in content filter, so every FLUX output (drafts included) goes through Content Safety image analysis before storage or display. Tool and MCP outputs are screened in code with Prompt Shields because Foundry agent-level guardrails only apply to Foundry-hosted agents (doc 13).

### 4.4 Save an asset (MCP `save_asset`)

```text
composer (api) --MCP streamable HTTP, header x-api-key--> ca-jr-mcp (IDC)
   mcp: validate args, idempotency key
   mcp --> Blob assets/{tenantId}/{assetId}.jpg (IDC)
   mcp --> Cosmos assets (status pending_approval), audit (IDC)
   mcp --> assets-idx push (SWC)
reviewer approves in web --> api --> Cosmos approvals + assets.status=approved (IDC)
```

The raw model output (with its C2PA manifest) stays in `raw-generations`; the composed file in `assets` links back to it (lineage). Human approval is mandatory before an asset is marked approved.

### 4.5 Find similar assets (MCP `find_similar_assets`)

```text
caller: api (style references for art_director) or a Foundry prompt agent in proj-jr-{env}
   --> ca-jr-mcp (IDC) find_similar_assets(query text or assetId, tenantId, channel)
   mcp --> embed (text-embedding-3-large, EUS2) and/or Vision image vector (EUS)
   mcp --> assets-idx hybrid + semantic query, filter tenantId eq '{tenantId}' (SWC)
   mcp <-- asset ids + blob paths (no bytes)
   api mints short-lived user delegation read SAS in IDC for display
```

`ca-jr-mcp` uses external ingress (00) because a Foundry prompt agent can only reach public MCP endpoints in the Basic agent setup (doc 15). Every call must carry the `x-api-key` header (Key Vault secret `mcp-api-key`), and the server sets `allowed_hosts` to its own FQDN. Pilot hardening (Entra or APIM in front): [11-security-hardening-for-pilot](11-security-hardening-for-pilot.md).

### 4.6 What leaves Indonesia

| Data | Destination | At rest? |
|---|---|---|
| Prompts, photos, generated images, copy | Model processing (Global Standard: any Azure region; data at rest for stateful features in the US geography) | Transient, except stateful features (evals, agent threads) in EUS2 |
| Image pixels for embeddings and OCR | EUS | Transient |
| Asset metadata, captions, OCR text, vectors, brand book chunks | SWC Search | Yes |

Pitch wording: "originals and outputs are stored in Indonesia; AI processing runs in Microsoft US and EU regions." Source: [data privacy for Models sold by Azure](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy), [deployment types](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types).

## 5. Environments

Same Bicep, same names pattern, selected by `AZURE_ENV_NAME` (`environmentName`). One resource group per environment.

| Aspect | `dev` | `demo` | `pilot` |
|---|---|---|---|
| Purpose | Build and spikes (S1 to S10 in doc 18) | Hackathon judging, stable URL | Small real-user trial (one marketing team or UMKM cohort) |
| Lifetime | Days; `azd down --purge` often | Event week; code freeze 3 h before demo | Months |
| Data | Fictional brands, synthetic photos | Fictional brands, consented demo photos only | Real UMKM photos, consent text for cross-border processing |
| Model deployment type | Global Standard | Global Standard | Global Standard for `image-gpt2` (only option for `gpt-image-2`) and the other image engines; consider Data Zone Standard (US) for text and `embed` (doc 21) |
| Image quota | Default (5 to 9 req/min, plan for 5) | Increase requested on day 0 ([02](02-prerequisites-and-subscription.md#54-request-an-increase)); shortlist engines deployed (`image-gpt2`, `image-flare`, `image-flux`, optional `image-mai`) | Increase sized to monthly volume |
| Reasoning effort (00) | `chat` Luna `xhigh`, `vision-judge` / `chat-fallback` Sol `high` | Same | Same (Sol never above `high`) |
| Judge escalation (`JUDGE_ESCALATION_MODE`) | `borderline` | `borderline` for `t-umkm-busari`, `always` for `t-bank-nusantara-prima` | `borderline` for UMKM tenants, `always` for enterprise tenants |
| Key Vault purge protection | Off | Off | On (00) |
| Tracing content recording | On | On for the demo tenant only | Off by default |
| Web auth | None or ACA built-in auth | ACA built-in auth or obscure URL (open question) | Entra ID (bank) / app login (UMKM) |
| MCP auth | External ingress + `x-api-key` | External ingress + `x-api-key` | Entra (project managed identity, **PREVIEW** connection types) or APIM gateway (00, [11](11-security-hardening-for-pilot.md)) |
| Run execution | In-process, `api` 1 replica | In-process, `api` 1 replica | Queue + worker app or Container Apps job (doc 17, pattern "pilot grade"); requires a change to 00 |
| Budget alert | USD 30/day | USD 30/day | Monthly budget, about USD 700 (doc 17 estimate); see [09](09-cost-and-teardown.md) |

Everything else (SKUs, regions, names) is identical across environments per 00. Any pilot-only change to SKU or topology must be made in 00 first.

## 6. Deployment approach

Tooling: Azure Developer CLI (`azd`), Bicep with Azure Verified Modules (`br/public:avm/...`), GitHub Actions with OIDC (00).

```text
azd env new <env>  -> set 4 location vars + owner tag
azd provision      -> Bicep (subscription scope): RG-RnD-JagaRupa + all resources + RBAC + model deployments (serial)
   postprovision hook (scripts, idempotent) -> data-plane setup and smoke tests
azd deploy         -> build 3 images, push to crjr..., update ca-jr-web / ca-jr-api / ca-jr-mcp
azd down --purge   -> teardown, purge soft-deleted Key Vault and AI accounts
```

Step-by-step commands: [05-deployment-runbook](05-deployment-runbook.md). Checks after each step: [07-verification-and-smoke-tests](07-verification-and-smoke-tests.md).

| Step | Plane | What it does |
|---|---|---|
| `azd provision` | Control plane (ARM/Bicep) | Resource group, identities, monitoring, ACR, ACA env and apps (placeholder image), Storage + containers, Cosmos account/db/containers, Key Vault, both AI accounts, project `proj-jr-{env}`, 5 text/embedding deployments (`chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`) plus the enabled image engines from the `imageEngines` array (`@batchSize(1)`, capacities and `JR_DEPLOY_*` flags from `main.parameters.json`), guardrail and blocklists where ARM supports them, Search service, all role assignments (ARM RBAC plus Cosmos SQL role assignments) |
| `postprovision` hook | Data plane | Create/update `assets-idx`; create `ks-brandbooks` and `kb-brand` (**PREVIEW** API versions for agentic retrieval features); upload seed brand book to `brandbooks`; blocklist items for `jr-id-terms` and `jr-brand-banned`; generate and store `mcp-api-key` in Key Vault; project connections (Search, App Insights) if not done in Bicep; smoke test each endpoint with retries (RBAC propagation can take minutes) |
| `azd deploy` | App | Container images for `web`, `api`, `mcp` |

Why a hook instead of Bicep for the index and knowledge base: they are Search data-plane objects, not ARM resources. azd runs hooks declared in `azure.yaml` ([azd hooks](https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-extensibility)); running `provision` and `deploy` separately lets you verify infra before shipping code ([full-stack deployment](https://learn.microsoft.com/azure/developer/azure-developer-cli/full-stack-deployment)).

Day-0 order of risk: run `azd provision` early on day 0, because Search capacity in `swedencentral` and `gpt-image-2` quota in `eastus2` are the two things most likely to block (doc 18, R02 and R03).

## 7. Document map

| # | File | Contents |
|---|---|---|
| 00 | [00-conventions.md](00-conventions.md) | Source of truth: names, regions, SKUs, deployments, tags |
| 01 | [01-overview.md](01-overview.md) | This file: topology, inventory, flows, environments, approach |
| 02 | [02-prerequisites-and-subscription.md](02-prerequisites-and-subscription.md) | Tools, permissions, resource providers, region and quota checks, policy, pre-flight checklist |
| 03 | [03-infrastructure-as-code.md](03-infrastructure-as-code.md) | `azure.yaml`, Bicep layout, AVM modules, parameters, model deployments, azd env vars |
| 04 | [04-identity-rbac-config-secrets.md](04-identity-rbac-config-secrets.md) | Managed identities, role matrix (ARM and data plane), app configuration, Key Vault secrets |
| 05 | [05-deployment-runbook.md](05-deployment-runbook.md) | `azd provision`, postprovision data-plane setup, `azd deploy`, per environment |
| 06 | [06-cicd-github-actions.md](06-cicd-github-actions.md) | `azd pipeline config`, OIDC, workflows, environment promotion |
| 07 | [07-verification-and-smoke-tests.md](07-verification-and-smoke-tests.md) | Post-deploy checks per endpoint and per flow in section 4 |
| 08 | [08-observability-and-operations.md](08-observability-and-operations.md) | App Insights, Foundry tracing, evaluations, alerts, day-2 operations |
| 09 | [09-cost-and-teardown.md](09-cost-and-teardown.md) | Cost estimates, budgets, cost levers, `azd down --purge` |
| 10 | [10-troubleshooting.md](10-troubleshooting.md) | 403 (RBAC), 429 (quota), 421 (MCP host), 240 s SSE cut, provisioning failures |
| 11 | [11-security-hardening-for-pilot.md](11-security-hardening-for-pilot.md) | Entra auth, MCP behind Entra/APIM, network restrictions, residency, purge protection |

## 8. Inconsistencies and open items

Items 1 to 6 were raised against the first version of 00 and are **resolved** by the 2026-09-29 update of [00-conventions](00-conventions.md).

| # | Item | Status | Resolution |
|---|---|---|---|
| 1 | `ca-jr-mcp` ingress ("internal + Foundry-reachable" was contradictory) | Resolved | 00: external ingress protected by `x-api-key`; pilot moves to Entra/APIM |
| 2 | Run events store (docs 12 and 17 used an `events` container, 00 had none) | Resolved | 00: Cosmos `events` container, partition key `/runId`, TTL 7 days |
| 3 | Storage container names (doc 21 used `raw/`, `cutouts/`, ...) | Resolved | 00 names win; `raw-generations` (C2PA originals) and `cutouts` (segmented product PNGs) added |
| 4 | Identities, index and project names differ in docs 17 and 21 | Resolved | 00 names win: `id-jr-api`/`id-jr-mcp`/`id-jr-web`, `assets-idx`, `proj-jr-{env}` |
| 5 | Fallback image models missing from 00 | Superseded | 00 (GPT-6 update, [22](../research/technical/22-model-selection.md)): no fixed fallback chain; the image engine is user-selectable per run with a tenant default (`image-gpt2`), auto-fallback follows `IMAGE_MODEL_FALLBACK_ORDER`. `image-fallback` renamed `image-gpt15` (optional); MAI-Image is engine `image-mai` on `ai-jr-eus-*`. Note: `gpt-image-1.5` and `gpt-image-1-mini` are limited access, see [02 section 6](02-prerequisites-and-subscription.md#6-foundry-and-azure-openai-access) |
| 6 | `gpt-image-2` default quota differs across Learn pages | Resolved | 00: 5 to 9 req/min, plan for 5, request increase on day 0 |
| 7 | Cross-region Foundry IQ (KB model connection and prompt-agent-to-KB across SWC and EUS2) | Open, **UNVERIFIED** | Spike S4; fallback is a small AIServices account in SWC for the KB only (doc 21 section 10), which would need a 00 update |
| 8 | GPT-6 support in Foundry Agent Service (`jr-brand-agent`), Foundry evaluators and Foundry IQ | Open, **UNVERIFIED** (Agent Service, evaluators); Foundry IQ: GPT-6 unsupported as KB model | `kb-brand` points to `kb-model` (`gpt-5.6-luna`); if Agent Service rejects GPT-6, point `jr-brand-agent` at `kb-model` (00, [22](../research/technical/22-model-selection.md) open Q3) |
| 9 | `gpt-image-2.5-flare` / `-sunburst` region availability in eastus2 | Open, **UNVERIFIED** | Try on day 0 ([02](02-prerequisites-and-subscription.md)); if it fails, set `JR_DEPLOY_IMAGE_FLARE=false` |

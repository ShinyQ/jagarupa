# 04. Identity, RBAC, configuration and secrets

> Scope: every identity JagaRupa (`jr`) uses, every role assignment it needs (including cross-region ones), the runtime configuration catalog per app, the single Key Vault secret and how Container Apps consume it, local development and rotation. Names, regions and deployment names come from [00-conventions](00-conventions.md). Bicep structure is in [03-infrastructure-as-code](03-infrastructure-as-code.md). Role names and IDs verified on 2026-09-29 against the [Azure built-in roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles) table on Microsoft Learn. Flags: **PREVIEW**, **UNVERIFIED**.

## TL;DR

- **Keyless everywhere.** Apps authenticate with their own user-assigned identity (`id-jr-api`, `id-jr-mcp`, `id-jr-web`) through `DefaultAzureCredential` + `AZURE_CLIENT_ID`. All AI, Search, Cosmos and Storage resources have local auth disabled.
- **One secret:** `mcp-api-key` in `kv-jr-{env}-{token5}`, consumed by `ca-jr-api` and `ca-jr-mcp` as a Container Apps Key Vault reference, and by the Foundry project connection for the MCP tool.
- **Use role definition GUIDs in Bicep**, not names. Foundry roles were renamed (Azure AI User is now **Foundry User**, Azure AI Project Manager is now **Foundry Project Manager**) ([Foundry RBAC](https://learn.microsoft.com/azure/foundry/concepts/rbac-foundry)).
- **Cosmos needs a data-plane SQL role assignment** (`Cosmos DB Built-in Data Contributor`, `00000000-0000-0000-0000-000000000002`); ARM roles grant no data access.
- Cross-region is not special for RBAC: all resources are in `RG-RnD-JagaRupa` in one subscription and tenant, so a role assignment on the Search service in Sweden Central is created exactly like one on Storage in Indonesia Central.

## 1. Identity model

| Identity | Type | Created by | Attached to | Used for |
|---|---|---|---|---|
| `id-jr-api` | User-assigned MI (indonesiacentral) | Bicep | `ca-jr-api` | Foundry models + Content Safety (eastus2), Vision (eastus), Search (swedencentral), Cosmos, Blob, Key Vault ref, ACR pull |
| `id-jr-mcp` | User-assigned MI | Bicep | `ca-jr-mcp` | Scoped Blob, Search, Cosmos access for MCP tools; Key Vault ref; ACR pull |
| `id-jr-web` | User-assigned MI | Bicep | `ca-jr-web` | ACR pull only (the browser calls `api` directly) |
| Search system identity | System-assigned on `srch-jr-{env}-{token}` | Bicep (`managedIdentities.systemAssigned`) | Search service | Knowledge source `ks-brandbooks` reads Blob `brandbooks`; embeddings and KB model calls to `ai-jr-eus2-*` |
| Foundry project identity | System-assigned on `proj-jr-{env}` | Bicep | Foundry project | Prompt agent calls KB `kb-brand` via the MCP `RemoteTool` connection (`ProjectManagedIdentity`) |
| Foundry account identity | System-assigned on `ai-jr-eus2-*` | Bicep | Foundry account | Nothing in the hackathon scope (no roles granted); kept for later capability hosts / CMK |
| Deployer | Entra user (`AZURE_PRINCIPAL_ID`, `principalType: User`) | Existing | n/a | `azd provision` / `azd deploy`, `postprovision` data-plane setup, local dev |
| GitHub OIDC identity | App registration + service principal with a federated credential (proposed name `sp-jr-gh-{env}`, not in 00-conventions) | `azd pipeline config --provider github` | GitHub Actions | CI `azd provision` + `azd deploy` + `postprovision`; no client secret |

Why one UAMI per app: least privilege per workload, identities survive app re-creation, and role assignments exist **before** the Container App is created (required for ACR pull and Key Vault references on the first revision).

## 2. RBAC matrix

All ARM assignments are created in Bicep (`infra/modules/rbac/all.bicep`), named `guid(scope.id, principalId, roleDefinitionId)` for idempotency, with `principalType: 'ServicePrincipal'` for managed identities. "Scope" is the narrowest practical resource.

### 2.1 Role catalog (verified names and IDs)

| Role | ID | Plane |
|---|---|---|
| Cognitive Services OpenAI User | `5e0bd9bd-7b93-4f28-af87-19fc36ad61bd` | ARM role, data actions on AI accounts |
| Cognitive Services User | `a97b65f3-24c7-4388-baec-2e87135dc908` | same |
| Foundry User (formerly Azure AI User) | `53ca6127-db72-4b80-b1b0-d745d6d5456d` | same |
| Foundry Project Manager (formerly Azure AI Project Manager) | `eadc314b-1a2d-4efa-be10-5d325db5065e` | same |
| Search Index Data Contributor | `8ebe5a00-799e-43f5-93ac-243d3dce84a7` | Search data plane |
| Search Index Data Reader | `1407120a-92aa-4202-b7e9-c0e197c71c8f` | Search data plane |
| Search Service Contributor | `7ca78c08-252a-4471-8644-bb5ff32d4ba0` | Search objects (indexes, KS, KB) |
| Storage Blob Data Contributor | `ba92f5b4-2d11-453d-a403-e96b0029c9fe` | Blob data plane |
| Storage Blob Data Reader | `2a2b9908-6ea1-4ae2-8e65-a410df84e7d1` | Blob data plane |
| Storage Blob Delegator | `db58b8e5-c6ad-4a2a-8342-4190687cbf4a` | user delegation key for SAS |
| Key Vault Secrets User | `4633458b-17de-408a-b874-0445c86b69e6` | Key Vault data plane |
| Key Vault Secrets Officer | `b86a8fe4-44ce-4948-aee5-eccb2c155cd7` | Key Vault data plane |
| AcrPull | `7f951dda-4ed3-4680-a7ca-43fe172d538d` | ACR |
| Contributor | `b24988ac-6180-42a0-ab88-20f7382dd24c` | ARM |
| User Access Administrator | `18d7d88d-d35e-4fb5-a5c3-7773c20a72d9` | ARM |
| Role Based Access Control Administrator | `f58310d9-a9f6-439a-9e8d-f62e7b41a168` | ARM (supports conditions) |
| Cosmos DB Built-in Data Contributor | `00000000-0000-0000-0000-000000000002` | **Cosmos SQL role definition** (not ARM) |

### 2.2 Assignments

| # | Principal | Role | Scope (region) | Why |
|---|---|---|---|---|
| A1 | `id-jr-api` | Cognitive Services OpenAI User | `ai-jr-eus2-*` (eastus2) | Inference on `chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`, and every enabled image engine on this account (`image-gpt2`, `image-flare`, `image-sunburst`, `image-flux`, `image-kontext`, `image-mini`, `image-gpt15`). FLUX calls on the BFL provider route are covered by A3 (Cognitive Services User) if OpenAI User alone is rejected (**UNVERIFIED**) |
| A2 | `id-jr-api` | Foundry User | `proj-jr-{env}` project (eastus2) | Invoke the Foundry prompt agent, read project connections, run evaluations |
| A3 | `id-jr-api` | Cognitive Services User | `ai-jr-eus2-*` (eastus2) | Content Safety: `text:analyze`, `image:analyze`, `text:shieldPrompt`, blocklists, groundedness (**PREVIEW**) |
| A4 | `id-jr-api` | Cognitive Services User | `ai-jr-eus-*` (eastus) | Vision multimodal embeddings 4.0, Read OCR, and the optional image engine `image-mai` (`MAI-Image-2.6-Flash`, **PREVIEW**) |
| A5 | `id-jr-api` | Search Index Data Contributor | `srch-jr-*` (swedencentral) | Push and query `assets-idx` |
| A6 | `id-jr-api` | Search Index Data Reader | `srch-jr-*` (swedencentral) | KB `kb-brand` retrieve (docs list Reader for retrieve; whether Contributor alone covers it is **UNVERIFIED**, so both are granted) |
| A7 | `id-jr-api` | Cosmos DB Built-in Data Contributor (SQL role assignment) | `cosmos-jr-{env}` data scope `/dbs/jr` | All seven containers (`tenants`, `brands`, `assets`, `runs`, `approvals`, `audit` on `/tenantId`; `events` on `/runId` for resumable SSE) |
| A8 | `id-jr-api` | Storage Blob Data Contributor | `stjr{env}{token}` account | Read/write `originals`, `library`, `assets`, `brandkits`, `brandbooks`, `raw-generations` (C2PA-signed originals), `cutouts` (segmented product PNGs) |
| A9 | `id-jr-api` | Storage Blob Delegator | `stjr{env}{token}` account | Mint user delegation SAS for previews (no account keys) |
| A10 | `id-jr-api` | Key Vault Secrets User | secret `mcp-api-key` (secret-level scope) | Container Apps Key Vault reference for `MCP_API_KEY` |
| A11 | `id-jr-api` | AcrPull | `crjr{env}{token}` | Image pull |
| M1 | `id-jr-mcp` | Storage Blob Data Contributor | container `assets` | Save and read approved assets |
| M2 | `id-jr-mcp` | Storage Blob Data Reader | containers `library` and `cutouts` | Read Smart Asset Library originals and product cutouts for tool results |
| M3 | `id-jr-mcp` | Storage Blob Delegator | `stjr{env}{token}` account | Short-lived read SAS in tool responses (delegator only works at account scope or above) |
| M4 | `id-jr-mcp` | Search Index Data Contributor | `srch-jr-*` (swedencentral) | Query and upsert `assets-idx` (index-level scope is a pilot hardening step, see 2.4) |
| M5 | `id-jr-mcp` | Cosmos DB Built-in Data Contributor (SQL) | data scope `/dbs/jr/colls/assets` | Asset metadata only |
| M6 | `id-jr-mcp` | Key Vault Secrets User | secret `mcp-api-key` | Validate inbound `x-api-key` |
| M7 | `id-jr-mcp` | AcrPull | `crjr{env}{token}` | Image pull |
| M8 (optional) | `id-jr-mcp` | Cognitive Services User | `ai-jr-eus-*` (eastus) | Only if a `find_similar` tool embeds a query image itself |
| W1 | `id-jr-web` | AcrPull | `crjr{env}{token}` | Image pull |
| S1 | Search system identity | Storage Blob Data Reader | container `brandbooks` (indonesiacentral) | Knowledge source indexer reads brand books ([Search to Storage with MI](https://learn.microsoft.com/azure/search/search-howto-managed-identities-storage)); widen to account scope only if the KS reports 403 |
| S2 | Search system identity | Cognitive Services User | `ai-jr-eus2-*` (eastus2) | `embed` vectorizer, `kb-model` (`gpt-5.6-luna`; GPT-6 is not a supported KB model) for KB query planning and image verbalization ([Foundry IQ quickstart](https://learn.microsoft.com/azure/foundry/agents/quickstarts/quickstart-foundry-iq-hosted-agent)). Covers the narrower Cognitive Services OpenAI User that vectorizer docs cite |
| P1 | Foundry project identity | Search Index Data Reader | `srch-jr-*` (swedencentral) | Prompt agent reads `kb-brand` via the KB MCP endpoint ([Foundry IQ connect](https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect)) |
| P2 | Foundry project identity | Foundry User | `ai-jr-eus2-*` account | Recommended for project identities at resource scope ([Foundry architecture](https://learn.microsoft.com/azure/foundry/concepts/architecture)) |
| D1 | Deployer | Owner, or Contributor + Role Based Access Control Administrator | subscription or `RG-RnD-JagaRupa` | Create RG, resources and role assignments (pre-existing, not Bicep) |
| D2 | Deployer | Search Service Contributor + Search Index Data Contributor | `srch-jr-*` | `postprovision`: create `assets-idx`, `ks-brandbooks`, `kb-brand`; seed and test |
| D3 | Deployer | Foundry Project Manager | `ai-jr-eus2-*` | Create project connections and the prompt agent; includes Foundry User actions |
| D4 | Deployer | Cognitive Services OpenAI User + Cognitive Services User | `ai-jr-eus2-*` and `ai-jr-eus-*` | Local dev runs `api` with the developer's token; blocklist items |
| D5 | Deployer | Cosmos DB Built-in Data Contributor (SQL) | `/` | Local dev, seed data |
| D6 | Deployer | Storage Blob Data Contributor | storage account | Local dev, upload seed brand books |
| D7 | Deployer | Key Vault Secrets Officer | `kv-jr-*` | Read/rotate `mcp-api-key` in `postprovision` and rotation |
| G1 | GitHub OIDC identity | Contributor | subscription (RG is created at subscription scope) or pre-created `RG-RnD-JagaRupa` | `azd provision` |
| G2 | GitHub OIDC identity | Role Based Access Control Administrator, **conditioned** to the role IDs in 2.1 | `RG-RnD-JagaRupa` | Create the Bicep role assignments; replaces azd's default `User Access Administrator` |
| G3 | GitHub OIDC identity | D2, D3, D6, D7 equivalents (`principalType: ServicePrincipal`, via `ciPrincipalId`) | same as D rows | `postprovision` in CI |

Notes:

- azd `pipeline config` grants **Contributor + User Access Administrator** at subscription scope by default; narrow with `--principal-role` ([azd reference](https://learn.microsoft.com/azure/developer/azure-developer-cli/reference)).
- Cosmos SQL role assignments need `Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments/write`, which **Contributor** has; the RBAC Administrator role alone does not grant it.
- Deployer D-rows are conditional in Bicep (`if (!empty(principalId))`); G3 rows are conditional on `ciPrincipalId`.
- Token audiences (for debugging 401 vs 403): AI accounts `https://cognitiveservices.azure.com/.default`, Foundry project `https://ai.azure.com/.default`, Search `https://search.azure.com/.default`, Storage `https://storage.azure.com/.default`, Cosmos `https://<account>.documents.azure.com/.default`, Key Vault `https://vault.azure.net/.default`.

### 2.3 Bicep patterns

ARM role assignment on a cross-region resource (same RG):

```bicep
resource search 'Microsoft.Search/searchServices@2025-05-01' existing = { name: searchName }          // swedencentral
resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: foundryName }  // eastus2

var roles = {
  searchIndexDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  cognitiveServicesUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
}

resource apiSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(search.id, apiPrincipalId, roles.searchIndexDataContributor)
  scope: search
  properties: {
    principalId: apiPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexDataContributor)
  }
}

resource searchToFoundry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundry.id, searchPrincipalId, roles.cognitiveServicesUser)
  scope: foundry
  properties: {
    principalId: searchPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesUser)
  }
}
```

Narrow scopes use nested `existing` resources, for example a blob container (`Microsoft.Storage/storageAccounts/blobServices/containers`) or a Key Vault secret (`Microsoft.KeyVault/vaults/secrets`) as `scope`.

Cosmos data-plane assignment (not ARM):

```bicep
resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' existing = { name: cosmosName }

resource apiCosmos 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = {
  parent: cosmos
  name: guid(cosmos.id, apiPrincipalId, 'data-contributor', 'jr')
  properties: {
    principalId: apiPrincipalId
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'
    scope: '${cosmos.id}/dbs/jr'              // mcp: '${cosmos.id}/dbs/jr/colls/assets'
  }
}
```

Equivalent via the AVM Cosmos module param `sqlRoleAssignments: [{ principalId, roleDefinitionId, scope }]`. Source: [Cosmos RBAC with Entra ID](https://learn.microsoft.com/azure/cosmos-db/how-to-connect-role-based-access-control).

### 2.4 Hardening for the pilot

- Search: scope `id-jr-mcp` to the `assets-idx` index instead of the service (index-level role assignment; assign after the index exists, so it moves to `postprovision`) ([Search RBAC](https://learn.microsoft.com/azure/search/search-security-rbac)).
- Split `id-jr-api` Blob access per container (`raw-generations` write-only path, `brandbooks` read-only). More in [11-security-hardening-for-pilot](11-security-hardening-for-pilot.md).
- Replace the MCP API key with Entra auth (project managed identity connection, **PREVIEW**) and ACA built-in auth or APIM `validate-azure-ad-token` ([MCP auth in Foundry](https://learn.microsoft.com/azure/foundry/agents/how-to/mcp-authentication)).

## 3. Why these cross-region hops need no extra wiring

| Hop | Auth | Extra requirement |
|---|---|---|
| `api` (indonesiacentral) to Foundry / Content Safety (eastus2) | UAMI token, A1 to A3 | `customSubDomainName` on the account (Entra auth needs it) |
| `api` to Vision + optional `image-mai` engine (eastus) | UAMI token, A4 | `customSubDomainName` |
| `api`, `mcp` to Search (swedencentral) | UAMI token, A5, A6, M4 | `disableLocalAuth: true` means RBAC only; no keys to leak |
| Search (swedencentral) to Blob (indonesiacentral) | Search system MI, S1 | Blob stays on public endpoint + RBAC (no firewall) for the hackathon; if a Storage firewall is added later, re-check the Search trusted-service and region rules in the linked Search to Storage doc |
| Search (swedencentral) to Foundry (eastus2) | Search system MI, S2 | Keyless connections avoid the same-region rule for billable skills ([21 section 3.2](../research/technical/21-region-placement.md#32-same-region-requirements-and-how-the-placement-satisfies-them)); cross-region KB model calls are **UNVERIFIED** (spike S4) |
| Foundry project (eastus2) to Search KB (swedencentral) | Project MI, P1, `RemoteTool` connection (**PREVIEW**) | **UNVERIFIED** cross-region (spike S4) |
| Foundry prompt agent (eastus2) to `ca-jr-mcp` (indonesiacentral) | `x-api-key` from project connection `jr-mcp` | `ca-jr-mcp` has **external** ingress (00-conventions); the header is the only gate, so the key is mandatory on every route except `/healthz` |

## 4. Environment variable catalog

Source legend: **azd** = Bicep output passed into the Container App env (and available via `azd env get-values`); **KV** = Container Apps secret with Key Vault reference, exposed via `secretRef`; **lit** = literal set in Bicep (from 00-conventions).

### 4.1 `ca-jr-api`

| Name | Example | Source |
|---|---|---|
| `AZURE_CLIENT_ID` | `<id-jr-api clientId>` | azd (identity module) |
| `AZURE_TENANT_ID` | `<tenant guid>` | azd |
| `APP_ENV` | `dev` | lit (`environmentName`) |
| `AZURE_AI_ENDPOINT` | `https://ai-jr-eus2-<token>.cognitiveservices.azure.com/` | azd |
| `AZURE_OPENAI_ENDPOINT` | `https://ai-jr-eus2-<token>.openai.azure.com/` | azd |
| `AZURE_AI_PROJECT_ENDPOINT` | `https://ai-jr-eus2-<token>.services.ai.azure.com/api/projects/proj-jr-dev` | azd |
| `AZURE_CONTENT_SAFETY_ENDPOINT` | same as `AZURE_AI_ENDPOINT` | azd |
| `AZURE_VISION_ENDPOINT` | `https://ai-jr-eus-<token>.cognitiveservices.azure.com/` | azd |
| `AOAI_DEPLOYMENT_CHAT` | `chat` (`gpt-6-luna`) | lit |
| `AOAI_DEPLOYMENT_VISION_JUDGE` | `vision-judge` (`gpt-6-sol`) | lit |
| `AOAI_DEPLOYMENT_CHAT_FALLBACK` | `chat-fallback` (`gpt-6-sol`) | lit |
| `AOAI_DEPLOYMENT_KB_MODEL` | `kb-model` (`gpt-5.6-luna`) | lit |
| `AOAI_DEPLOYMENT_EMBED` | `embed` | lit |
| `CHAT_REASONING_EFFORT` | `xhigh` (every `chat` / `gpt-6-luna` call, 00; the only allowed value) | azd output |
| `JUDGE_REASONING_EFFORT` | `high` (`vision-judge` / `gpt-6-sol`; ceiling, 00) | azd output |
| `FALLBACK_REASONING_EFFORT` | `high` (`chat-fallback` / `gpt-6-sol`; ceiling, 00) | azd output |
| `GUARDIAN_FIRST_PASS_DEPLOYMENT` | `chat` (two-stage Guardian: Luna `xhigh` first pass, Sol `high` final verdict) | lit |
| `JUDGE_ESCALATION_MODE` | `umkm=borderline,enterprise=always` (per tenant tier: `borderline` escalates only runs near the threshold, about 30% of UMKM runs; `always` sends every run to `vision-judge`) | azd output |
| `JUDGE_BORDERLINE_MARGIN` | `8` (rubric points either side of the pass threshold that count as borderline) | azd output |
| `IMAGE_MODELS_ENABLED` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash` (only engines actually deployed) | azd (from `JR_DEPLOY_IMAGE_*`) |
| `IMAGE_MODEL_DEFAULT` | `gpt-image-2` | azd (`JR_IMAGE_MODEL_DEFAULT`) |
| `IMAGE_MODELS_ALLOWED_UMKM` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro` | lit |
| `IMAGE_MODELS_ALLOWED_ENTERPRISE` | `*` (all enabled) | lit |
| `IMAGE_MODEL_FALLBACK_ORDER` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash` | lit |
| `IMAGE_ALLOW_PREVIEW_MODELS` | `false` (set `true` for the demo if MAI is shown) | azd |
| `IMAGE_AUTO_FALLBACK` | `true` | lit |
| `IMAGE_DEPLOYMENTS` | JSON map engine to deployment, for example `{"gpt-image-2":"image-gpt2","gpt-image-2.5-flare":"image-flare","flux-2-pro":"image-flux","mai-image-2.6-flash":"image-mai"}` | azd output |
| `IMAGE_ENDPOINTS` | JSON map engine to endpoint (`https://ai-jr-eus2-<token>.openai.azure.com/openai/v1/`, `https://ai-jr-eus2-<token>.api.cognitive.microsoft.com`, `https://ai-jr-eus-<token>.services.ai.azure.com`) | azd output |
| `IMAGE_RATE_LIMITS_RPM` | `gpt-image-2=5,gpt-image-2.5-flare=5,flux-2-pro=15,mai-image-2.6-flash=6` (per-engine client-side limiter; replaces `IMAGE_RATE_LIMIT_RPM`) | azd |
| `GUARDRAIL_POLICY` | `jr-guardrail` | lit (informational, for logs) |
| `CONTENT_SAFETY_BLOCKLISTS` | `jr-id-terms,jr-brand-banned` | lit |
| `AZURE_SEARCH_ENDPOINT` | `https://srch-jr-dev-<token>.search.windows.net` | azd |
| `AZURE_SEARCH_INDEX` | `assets-idx` | lit |
| `AZURE_SEARCH_KNOWLEDGE_BASE` | `kb-brand` | lit |
| `AZURE_SEARCH_KNOWLEDGE_SOURCE` | `ks-brandbooks` | lit |
| `AZURE_SEARCH_API_VERSION` | `2026-04-01` (index); KB calls pin `2026-08-01-preview` (**PREVIEW**) | lit |
| `AZURE_COSMOS_ENDPOINT` | `https://cosmos-jr-dev.documents.azure.com:443/` | azd |
| `AZURE_COSMOS_DATABASE` | `jr` | lit |
| `AZURE_COSMOS_EVENTS_CONTAINER` | `events` (partition `/runId`, TTL 7 days) | lit |
| `AZURE_STORAGE_BLOB_ENDPOINT` | `https://stjrdev<token>.blob.core.windows.net/` | azd |
| `STORAGE_CONTAINERS` | `originals,library,assets,brandkits,brandbooks,raw-generations,cutouts` | lit |
| `MCP_SERVER_URL` | `https://ca-jr-mcp.<hash>.indonesiacentral.azurecontainerapps.io/mcp` | azd (mcp FQDN) |
| `MCP_API_KEY` | `secretRef: mcp-api-key` | KV |
| `CORS_ALLOWED_ORIGINS` | `https://ca-jr-web.<hash>.indonesiacentral.azurecontainerapps.io` | azd (web FQDN) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | `InstrumentationKey=...;IngestionEndpoint=...` | azd (not a secret) |
| `OTEL_SERVICE_NAME` | `jr-api` | lit |
| `RUN_REGISTRY` | `memory` (max 1 replica) | lit |
| `SSE_MAX_STREAM_SECONDS` / `SSE_HEARTBEAT_SECONDS` | `200` / `15` | lit ([17 section 2](../research/technical/17-platform-and-deploy.md#2-sse-and-long-running-image-jobs)) |

Removed with the GPT-6 / selectable image engine update ([22 section 5.2](../research/technical/22-model-selection.md#52-app-settings-for-ca-jr-api-extends-04)): `AOAI_DEPLOYMENT_IMAGE`, `AOAI_DEPLOYMENT_IMAGE_FALLBACK`, `VISION_DEPLOYMENT_IMAGE_MAI` (superseded by the `IMAGE_DEPLOYMENTS` / `IMAGE_ENDPOINTS` maps) and `IMAGE_RATE_LIMIT_RPM`. Changed with the reasoning-effort decision (00, 2026-09-29): the escalation band is `JUDGE_BORDERLINE_MARGIN=8` (rubric points, matching 00 and [22 section 5.2](../research/technical/22-model-selection.md#52-app-settings-for-ca-jr-api-extends-04)), and the earlier `low` / `medium` effort values are gone.

Effort validation: at startup the api refuses to boot (and `/healthz` reports the error) if `JUDGE_REASONING_EFFORT` or `FALLBACK_REASONING_EFFORT` is above `high` (`xhigh`, `max`) or if `CHAT_REASONING_EFFORT` is not `xhigh`; per-request overrides above `high` for a Sol deployment are rejected with HTTP 400. Reasoning calls at `xhigh` can run for tens of seconds, so the model client uses streaming and a raised read timeout (see [10](10-troubleshooting.md)).

`web` and `mcp` FQDNs are known only after their apps exist; build the default FQDN in Bicep from the environment's `defaultDomain` output (`ca-jr-web.${acaEnv.defaultDomain}`) to avoid a dependency cycle.

### 4.2 `ca-jr-mcp`

| Name | Example | Source |
|---|---|---|
| `AZURE_CLIENT_ID` | `<id-jr-mcp clientId>` | azd |
| `MCP_API_KEY` | `secretRef: mcp-api-key` | KV |
| `MCP_ALLOWED_HOSTS` | `ca-jr-mcp.<hash>.indonesiacentral.azurecontainerapps.io` | azd (DNS rebinding protection, [15](../research/technical/15-mcp-tools.md)) |
| `MCP_REQUIRE_API_KEY` | `true` (external ingress; never disable outside local dev) | lit |
| `AZURE_SEARCH_ENDPOINT` / `AZURE_SEARCH_INDEX` | as api / `assets-idx` | azd / lit |
| `AZURE_STORAGE_BLOB_ENDPOINT` | as api | azd |
| `STORAGE_ASSETS_CONTAINER` / `STORAGE_LIBRARY_CONTAINER` / `STORAGE_CUTOUTS_CONTAINER` | `assets` / `library` / `cutouts` | lit |
| `AZURE_COSMOS_ENDPOINT` / `AZURE_COSMOS_DATABASE` / `AZURE_COSMOS_CONTAINER` | as api / `jr` / `assets` | azd / lit |
| `AZURE_VISION_ENDPOINT` | only if M8 is enabled | azd |
| `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME=jr-mcp` | | azd / lit |

### 4.3 `ca-jr-web`

| Name | Example | Source |
|---|---|---|
| `API_BASE_URL` | `https://ca-jr-api.<hash>.indonesiacentral.azurecontainerapps.io` | azd (api FQDN) |
| `AZURE_CLIENT_ID` | `<id-jr-web clientId>` | azd (unused by code today) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | as api | azd |
| `NODE_ENV` | `production` | lit |

Serve `API_BASE_URL` to the browser at runtime (server component or `/config.json` route) instead of a `NEXT_PUBLIC_*` variable, which Next.js inlines at **build** time and would force a rebuild per environment.

## 5. Key Vault secrets and Container Apps references

| Secret | Value | Written by | Read by |
|---|---|---|---|
| `mcp-api-key` | 64 hex chars (`openssl rand -hex 32`) | Bicep (`keyvault.bicep`) from the `@secure()` param `mcpApiKey`, seeded by `preprovision` into azd env `JR_MCP_API_KEY` | `ca-jr-api` (KV ref, A10), `ca-jr-mcp` (KV ref, M6), `postprovision` (writes it into the Foundry connection `jr-mcp`) |

That is the only secret. Everything else is a managed identity token or a non-secret endpoint. Vault: RBAC mode (`enableRbacAuthorization: true`), soft delete 90 days, purge protection only for `pilot`.

Container Apps reference (versionless URL so rotation is picked up):

```bicep
secrets: [
  {
    name: 'mcp-api-key'
    keyVaultUrl: '${keyVaultUri}secrets/mcp-api-key'   // no version segment
    identity: apiIdentityResourceId                    // UAMI resource ID, needs Key Vault Secrets User
  }
]
containers: [ {
  name: 'main'
  env: [ { name: 'MCP_API_KEY', secretRef: 'mcp-api-key' } ]
} ]
```

With a versionless URL, Container Apps fetches the latest version within 30 minutes and restarts active revisions that reference it in env vars ([manage secrets](https://learn.microsoft.com/azure/container-apps/manage-secrets#reference-secret-from-key-vault)). If the role assignment has not propagated when the first revision starts, the revision fails; re-run `azd provision` or restart the revision ([troubleshooting](https://learn.microsoft.com/azure/container-apps/troubleshoot-deployment-errors)).

## 6. Local development

```bash
azd auth login && az login --tenant <tenant>      # same account; roles D2 to D7
azd env select dev
azd env get-values > api/.env                     # endpoints, names; gitignored
# remove AZURE_CLIENT_ID from api/.env so the credential chain uses your developer login
az keyvault secret show --vault-name "$AZURE_KEY_VAULT_NAME" -n mcp-api-key --query value -o tsv   # if running mcp locally
```

- Code uses `DefaultAzureCredential()` (Python `azure-identity`, async variant in FastAPI). Locally it resolves to the Azure CLI or azd developer credential; in ACA it resolves to `ManagedIdentityCredential` with `AZURE_CLIENT_ID`. For deterministic production behavior, prefer `ManagedIdentityCredential(client_id=os.environ["AZURE_CLIENT_ID"])` when `APP_ENV != "local"`.
- Local `api` talks to the same cloud resources as the deployed app (no emulators in the hackathon setup).
- `mcp` locally: `MCP_API_KEY` from the command above, `MCP_ALLOWED_HOSTS=localhost:*`.
- A 403 right after `azd provision` is usually RBAC propagation (up to about 10 minutes); retry before debugging ([10-troubleshooting](10-troubleshooting.md)).

## 7. Secret and credential rotation

| Credential | Rotation |
|---|---|
| `mcp-api-key` | 1) `NEW=$(openssl rand -hex 32)`; 2) write `"$NEW,$OLD"` as a new version of `mcp-api-key` (the MCP server accepts any comma-separated key; clients send the first); 3) wait up to 30 minutes (or restart revisions) so `api` and `mcp` pick it up; 4) re-run `postprovision` step 6 to update the Foundry connection `jr-mcp`; 5) write `"$NEW"` alone; 6) `azd env set JR_MCP_API_KEY "$NEW"` so the next `azd provision` does not roll it back. Cadence: after the hackathon, then every 90 days or on any exposure |
| Managed identity tokens | Automatic (platform), nothing to rotate |
| GitHub OIDC | No secret; federated credential bound to `repo:<org>/<repo>:ref:refs/heads/main` and `environment:<env>`; remove the credential to revoke |
| App Insights connection string | Not a secret; regenerate only if ingestion is abused (then consider Entra-authenticated ingestion with Monitoring Metrics Publisher, `3913510d-42f4-4e42-8a64-420c390055eb`) |
| Account / admin keys (AI, Search, Cosmos, Storage, ACR) | Disabled (`disableLocalAuth`, `allowSharedKeyAccess: false`, `acrAdminUserEnabled: false`); nothing to rotate |

## 8. Open issues and inconsistencies

- 00-conventions lists only three UAMIs; the GitHub identity (app registration created by `azd pipeline config`, details in [06-cicd-github-actions](06-cicd-github-actions.md)) and the Foundry connection / agent names (`jr-mcp`, `jr-kb-brand-mcp`) are **proposed** here. The image engine deployment names (including `image-mai`) are now defined in 00.
- **UNVERIFIED:** whether Search Index Data Contributor alone allows KB retrieve (A6 grants Reader as well); cross-region Foundry IQ (S2, P1); whether guardrail `raiBlocklists` equal Content Safety data-plane blocklists (affects A3 use).
- **PREVIEW:** `RemoteTool` project connections with `ProjectManagedIdentity`, KB API `2026-08-01-preview`, groundedness.

## Sources

- Azure built-in roles (names and IDs): https://learn.microsoft.com/azure/role-based-access-control/built-in-roles
- Foundry RBAC and role renames: https://learn.microsoft.com/azure/foundry/concepts/rbac-foundry
- Foundry architecture (project identity roles): https://learn.microsoft.com/azure/foundry/concepts/architecture
- Foundry IQ connect (project MI, Search Index Data Reader): https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect
- Foundry IQ hosted agent quickstart (role table): https://learn.microsoft.com/azure/foundry/agents/quickstarts/quickstart-foundry-iq-hosted-agent
- MCP authentication in Foundry: https://learn.microsoft.com/azure/foundry/agents/how-to/mcp-authentication
- Search RBAC: https://learn.microsoft.com/azure/search/search-security-rbac
- Search to Storage with managed identity: https://learn.microsoft.com/azure/search/search-howto-managed-identities-storage
- Cosmos DB RBAC with Entra ID: https://learn.microsoft.com/azure/cosmos-db/how-to-connect-role-based-access-control
- Container Apps secrets / Key Vault references: https://learn.microsoft.com/azure/container-apps/manage-secrets
- Container Apps image pull with managed identity: https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull
- azd pipeline config and CLI reference: https://learn.microsoft.com/azure/developer/azure-developer-cli/configure-devops-pipeline, https://learn.microsoft.com/azure/developer/azure-developer-cli/reference
- Research inputs: [17](../research/technical/17-platform-and-deploy.md), [21](../research/technical/21-region-placement.md), [11](../research/technical/11-foundry-iq.md), [13](../research/technical/13-guardrails-and-safety.md), [15](../research/technical/15-mcp-tools.md)

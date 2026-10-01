# 03. Infrastructure as code (azd + Bicep + Azure Verified Modules)

> Scope: how JagaRupa (`jr`) is provisioned with the Azure Developer CLI (`azd`) and Bicep, which Azure Verified Modules (AVM) back each concern, how the four-region placement is expressed, and what stays outside Bicep (data plane) and is created by hooks. Names, regions, SKUs and deployment names come from [00-conventions](00-conventions.md) and are not redefined here. Identity and RBAC details live in [04-identity-rbac-config-secrets](04-identity-rbac-config-secrets.md). Researched 2026-09-29 against Microsoft Learn and the AVM registry (MCR tag lists and `Azure/bicep-registry-modules` main branch). Flags: **PREVIEW**, **UNVERIFIED**.

> **As built (feature 002, 2026-09-30).** The code in `infra/` (quickstart: [`infra/README.md`](../../infra/README.md)) supersedes the research sketch below where they differ:
> - `targetScope = 'resourceGroup'` into the pre-existing `RG-RnD-JagaRupa`; Bicep does not create the RG.
> - Native resource types only (no AVM `br/public:` registry modules, for reliability), so the AVM version pins and "AVM defaults to override" list below are historical. Each regional module takes one explicit location param.
> - The Container Apps environment sends logs to `log-jr-dev` through an Azure Monitor diagnostic setting (no workspace shared key, no `listKeys`).
> - `ca-jr-api` has internal ingress, 1 vCPU / 2 Gi, min 1 and max 1 replica; `ca-jr-web` and `ca-jr-mcp` are external (`ca-jr-mcp` requires `x-api-key`).
> - Image engines come from `infra/contracts/image-engines.json`; engine ids equal the model names (`gpt-image-2`, `gpt-image-2.5-flare` 2026-09-08, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`). `image-sunburst` and `JUDGE_ESCALATION_MODE` are removed by the descope (borderline escalation only); `JR_DEPLOY_IMAGE_MAI` defaults to `false`.
> - `authMode` (azd `JR_AUTH_MODE`, default `identity`): `keys` is the dev-only exception of constitution XI v2.3.0 (issue #30); it enables local auth, the ACR admin user and an access-policy vault `kv-jr-{env}-{token5}-k`, and passes keys from `listKeys()` into Container App secrets only (see [infra/README.md](../../infra/README.md)).
> - Every ARM role assignment is behind `JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`, see [04](04-identity-rbac-config-secrets.md)); Cosmos SQL role assignments are always created. The output `JR_ROLE_ASSIGNMENT_PLAN` lists the assignments for `infra/scripts/grant-rbac.sh`.
> - App registrations `jr-api-dev` and `jr-web-dev` are created in Bicep (Microsoft Graph) when `JR_MANAGE_ENTRA_APPS=true`.
> - Hooks are the `jrhooks` Python package in `infra/hooks/` (POSIX `preprovision.sh` / `postprovision.sh` wrappers, run with `uv`). Data-plane names: container `playbooks`, knowledge source `ks-playbooks`, knowledge base `kb-umkm-playbook`, connections `jr-mcp` and `jr-kb-playbook-mcp`; the prompt agent `jr-playbook-agent` is owned by spec 008.
> - Ops resources (`ag-jr-dev`, alerts, `wb-jr-dev`, `budget-jr-dev`, diagnostic settings) are in `infra/modules/ops/`. Pilot hardening ([11](11-security-hardening-for-pilot.md)) is out of scope.

## TL;DR

- One `azd` project, three `containerapp` services (`web`, `api`, `mcp`), `infra/main.bicep` at **resource-group scope** into the pre-existing `RG-RnD-JagaRupa` (`indonesiacentral`).
- Every module takes an explicit location param: `locationApp` (indonesiacentral), `locationAi` (eastus2), `locationVision` (eastus), `locationSearch` (southeastasia). No module uses `resourceGroup().location` implicitly.
- AVM (`br/public:avm/res/...`) for everything except the Foundry account + project + model deployments + guardrail, which use native `Microsoft.CognitiveServices/*` resources because the AVM account module has no `projects` child and we need `@batchSize(1)` deployments and a `raiPolicy` dependency.
- **AVM defaults to override** (they would break the conventions): managed environment `publicNetworkAccess` defaults to `Disabled` and `zoneRedundant` to `true`; ACR defaults to `Premium`; Storage to `Standard_GRS` with shared key allowed; Search to `standard` with 3 replicas; Cosmos to `zoneRedundant: true` and public access `Disabled`; the Cognitive Services account module to public access `Disabled` when no `networkAcls` are given.
- Model deployments follow 00 (GPT-6 update, [22](../research/technical/22-model-selection.md)): `chat` (`gpt-6-luna`), `vision-judge` and `chat-fallback` (`gpt-6-sol`), `kb-model` (`gpt-5.6-luna`, the Foundry IQ KB model because GPT-6 is not a supported KB model), `embed`, and a user-selectable set of image engines built from one `imageEngines` array with a per-engine enable flag (`JR_DEPLOY_IMAGE_*`). Reasoning effort per 00: `chat` (Luna) always `xhigh`, `vision-judge` and `chat-fallback` (Sol) `high` as the ceiling; no other GPT-6 model and never `max`. Bicep constrains the effort params with `@allowed` and emits them as api settings (section 6).
- Data plane objects (Search index, Foundry IQ knowledge source and base, blocklist items, Foundry prompt agent, project connections for MCP and KB) are created by the `postprovision` hook with idempotent `PUT`s. Foundry IQ has **no ARM/Bicep resource type** (it lives in the Search data plane).

## 1. azd project layout

```text
jagarupa/
├── azure.yaml
├── .azure/                      # azd env state (gitignored)
├── web/                         # Next.js, Dockerfile
├── api/                         # FastAPI + Agent Framework workflow, Dockerfile
├── mcp/                         # MCP SDK v2 server, Dockerfile
├── infra/                       # see section 2
└── .github/workflows/azure-dev.yml
```

`azure.yaml`:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/Azure/azure-dev/main/schemas/v1.0/azure.yaml.json
name: jr
metadata:
  template: jr-infra@0.1.0
infra:
  provider: bicep
  path: infra
  module: main
services:
  web:
    project: ./web
    language: js
    host: containerapp
    docker: { path: ./Dockerfile, remoteBuild: true }
  api:
    project: ./api
    language: py
    host: containerapp
    docker: { path: ./Dockerfile, remoteBuild: true }
  mcp:
    project: ./mcp
    language: py
    host: containerapp
    docker: { path: ./Dockerfile, remoteBuild: true }
hooks:
  preprovision:
    posix:   { shell: sh,   run: ./infra/hooks/preprovision.sh,  interactive: false }
    windows: { shell: pwsh, run: ./infra/hooks/preprovision.ps1, interactive: false }
  postprovision:
    posix:   { shell: sh,   run: ./infra/hooks/postprovision.sh,  interactive: false }
    windows: { shell: pwsh, run: ./infra/hooks/postprovision.ps1, interactive: false }
```

Notes:

- `host: containerapp` finds the target app by the tag `azd-service-name` (`web`, `api`, `mcp`), so each Container App module must set that tag in addition to the convention tags ([azure.yaml schema](https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-schema)).
- `azd` pushes images to the registry in the `AZURE_CONTAINER_REGISTRY_ENDPOINT` output. `remoteBuild: true` builds in ACR, so the laptop and CI do not need Docker.
- When both `posix` and `windows` are present, `run`/`shell` must be inside the platform objects ([hooks](https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-extensibility)).
- `postprovision.sh` is a thin wrapper that runs `python infra/hooks/postprovision.py` (one implementation for both platforms). azd can also run `.py` hooks directly ([multi-language hooks](https://learn.microsoft.com/azure/developer/azure-developer-cli/hooks-multi-language)).

## 2. `infra/` tree

```text
infra/
├── main.bicep                    # targetScope = 'resourceGroup' (deploys into existing RG-RnD-JagaRupa, see 00); module wiring + outputs
├── main.parameters.json          # maps azd env vars to params
├── abbreviations.json            # optional; names follow 00-conventions
├── modules/
│   ├── monitoring.bicep          # Log Analytics + App Insights          (locationApp)
│   ├── identity.bicep            # id-jr-api, id-jr-mcp, id-jr-web       (locationApp)
│   ├── registry.bicep            # ACR Basic                             (locationApp)
│   ├── storage.bicep             # StorageV2 ZRS + 7 containers          (locationApp)
│   ├── cosmos.bicep              # serverless, db jr, 7 containers       (locationApp)
│   ├── keyvault.bicep            # RBAC vault + mcp-api-key secret       (locationApp)
│   ├── aca-env.bicep             # cae-jr-{env}, Consumption profile     (locationApp)
│   ├── containerapp.bicep        # reusable wrapper, preserves image     (locationApp)
│   ├── foundry.bicep             # ai-jr-eus2-*, project, raiPolicy, blocklist shells, text + image engine deployments (locationAi)
│   ├── vision.bicep              # ai-jr-eus-* (no project), optional image engine image-mai (locationVision)
│   ├── search.bicep              # srch-jr-*, Basic, semantic free, RBAC (locationSearch)
│   └── rbac/
│       ├── all.bicep             # every assignment in doc 04 section 2
│       ├── role.bicep            # generic ARM role assignment on any resource in the RG
│       └── cosmos-sql-role.bicep # Cosmos data-plane role assignment
├── hooks/
│   ├── preprovision.sh / .ps1
│   ├── postprovision.sh / .ps1   # wrappers
│   └── postprovision.py          # data-plane setup (section 7)
├── search/
│   ├── assets-idx.json           # index definition
│   ├── ks-playbooks.json         # knowledge source (PREVIEW api-version)
│   └── kb-umkm-playbook.json     # knowledge base (PREVIEW api-version)
└── data/
    ├── blocklists/jr-id-terms.txt
    └── blocklists/jr-brand-banned.txt
```

## 3. Module map to Azure Verified Modules

Versions are the latest stable tags on `mcr.microsoft.com/v2/bicep/avm/<path>/tags/list` checked on 2026-09-29. Pin exactly; bump deliberately. Index: [AVM Bicep resource modules](https://azure.github.io/Azure-Verified-Modules/indexes/bicep/bicep-resource-modules/), source: [Azure/bicep-registry-modules](https://github.com/Azure/bicep-registry-modules/tree/main/avm).

| Local module | Resource(s) (from 00-conventions) | AVM reference | Location param | Overrides vs AVM defaults |
|---|---|---|---|---|
| (in `main.bicep`) | `RG-RnD-JagaRupa` | `br/public:avm/res/resources/resource-group:0.4.4` (or native `Microsoft.Resources/resourceGroups`) | `locationApp` | none |
| `monitoring.bicep` | `log-jr-{env}` | `br/public:avm/res/operational-insights/workspace:0.16.1` | `locationApp` | `skuName: 'PerGB2018'`, `dataRetention: 30` |
| `monitoring.bicep` | `appi-jr-{env}` | `br/public:avm/res/insights/component:0.8.0` | `locationApp` | `workspaceResourceId` = workspace |
| `identity.bicep` | `id-jr-api`, `id-jr-mcp`, `id-jr-web` | `br/public:avm/res/managed-identity/user-assigned-identity:0.6.0` | `locationApp` | none |
| `registry.bicep` | `crjr{env}{token}` | `br/public:avm/res/container-registry/registry:0.13.1` | `locationApp` | `acrSku: 'Basic'` (default `Premium`), `acrAdminUserEnabled: false` |
| `storage.bicep` | `stjr{env}{token}` + containers `originals`, `library`, `assets`, `brandkits`, `playbooks`, `raw-generations` (C2PA-signed originals), `cutouts` (segmented product PNGs) | `br/public:avm/res/storage/storage-account:0.33.1` | `locationApp` | `skuName: 'Standard_ZRS'` (default GRS), `allowSharedKeyAccess: false` (default true), `defaultToOAuthAuthentication: true` |
| `cosmos.bicep` | `cosmos-jr-{env}`, db `jr`: `tenants`, `brands`, `assets`, `runs`, `approvals`, `audit` (`/tenantId`) and `events` (`/runId`, TTL 7 days) | `br/public:avm/res/document-db/database-account:0.21.1` | `locationApp` | `capacityMode: 'Serverless'`, `disableLocalAuthentication: true`, `zoneRedundant: false` for dev/demo (default true), `networkRestrictions.publicNetworkAccess: 'Enabled'` (default **Disabled**) |
| `keyvault.bicep` | `kv-jr-{env}-{token5}` + secret `mcp-api-key` | `br/public:avm/res/key-vault/vault:0.14.2` | `locationApp` | `enableRbacAuthorization: true`, `enablePurgeProtection: env == 'pilot'` (default true) |
| `aca-env.bicep` | `cae-jr-{env}` | `br/public:avm/res/app/managed-environment:0.16.0` | `locationApp` | `publicNetworkAccess: 'Enabled'` (default **Disabled**), `zoneRedundant: false` (default true needs a VNet), `workloadProfiles: [Consumption]`, `appLogsConfiguration` to Log Analytics |
| `containerapp.bicep` | `ca-jr-web`, `ca-jr-api`, `ca-jr-mcp` | `br/public:avm/res/app/container-app:0.23.0` | `locationApp` | `ingressAllowInsecure: false` (default true), `scaleSettings`, `workloadProfileName: 'Consumption'`, user-assigned identity, `registries`, Key Vault secret refs |
| `foundry.bicep` | `ai-jr-eus2-{token}`, `proj-jr-{env}`, deployments `chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`, enabled image engines from `imageEngines` (`image-gpt2`, `image-flare`, `image-flux`, `image-kontext`, `image-mini`, `image-gpt15`), `jr-guardrail`, blocklist shells | **Native** `Microsoft.CognitiveServices/accounts`, `/projects`, `/deployments`, `/raiPolicies`, `/raiBlocklists` (API `2025-06-01`). Alternatives: `br/public:avm/res/cognitive-services/account:0.19.1` (account + deployments, `allowProjectManagement`, no project) or `br/public:avm/ptn/ai-ml/ai-foundry:0.7.0` (pattern, brings its own Search/Cosmos/Storage; too opinionated for our split regions) | `locationAi` | n/a |
| `vision.bicep` | `ai-jr-eus-{token}` (+ optional image engine `image-mai`, `MAI-Image-2.6-Flash`, and a copy of `jr-guardrail` when it is enabled) | `br/public:avm/res/cognitive-services/account:0.19.1` | `locationVision` | `kind: 'AIServices'`, `sku: 'S0'`, `customSubDomainName`, `disableLocalAuth: true` (already default), `publicNetworkAccess: 'Enabled'` (default **Disabled** when no `networkAcls`) |
| `search.bicep` | `srch-jr-{env}-{token}` | `br/public:avm/res/search/search-service:0.13.0` | `locationSearch` | `sku: 'basic'` (default standard), `replicaCount: 1` (default 3), `partitionCount: 1`, `semanticSearch: 'free'`, `disableLocalAuth: true`, `managedIdentities: { systemAssigned: true }` |
| `rbac/role.bicep` | ARM role assignments | Native `Microsoft.Authorization/roleAssignments` (AVM `avm/ptn/authorization/resource-role-assignment:0.1.2` exists but deploys a nested deployment per assignment; native is simpler for ~40 assignments) | n/a | see [04](04-identity-rbac-config-secrets.md) |
| `rbac/cosmos-sql-role.bicep` | Cosmos data-plane assignments | via the AVM Cosmos `sqlRoleAssignments` param, or native `Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments` | n/a | see [04](04-identity-rbac-config-secrets.md) |

Considered and not used: `avm/ptn/azd/container-app-upsert:0.4.0` / `acr-container-app:0.5.0` (they preserve the image on re-provision but do not expose Key Vault secret references and scale limits as cleanly), `avm/ptn/azd/monitoring:0.2.1` (adds a dashboard we do not need).

## 4. Multi-region handling

- **One resource group** `RG-RnD-JagaRupa` whose metadata location is `indonesiacentral` (= `AZURE_LOCATION`). Resource location is independent of RG location, so the Foundry account (eastus2), Vision (eastus) and Search (southeastasia) live in the same RG. RG metadata stays in Indonesia.
- **Per-module `location` param**, wired from four top-level params. azd prompts for `AZURE_LOCATION` only; the other three are azd env vars with defaults (`AZURE_AI_LOCATION`, `AZURE_VISION_LOCATION`, `AZURE_SEARCH_LOCATION`), so a day-0 fallback from [21 section 10](../research/technical/21-region-placement.md#10-fallbacks) is `azd env set AZURE_SEARCH_LOCATION <region>` plus `azd provision`.
- **Cross-region references** are plain resource IDs and endpoints passed as module outputs; role assignments are scoped to the target resource regardless of its region (same subscription, same tenant).
- **Never** use `@allowed` on the location params (azd templates such as `get-started-with-ai-agents` restrict `AZURE_LOCATION`; drop that).
- `preprovision` checks model quota in `locationAi` (and `locationVision` when `image-mai` is enabled) and that the subscription's allowed-locations policy includes all four regions (see section 7.1).

## 5. Snippets

### 5.1 `main.parameters.json`

```json
{
  "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
  "contentVersion": "1.0.0.0",
  "parameters": {
    "environmentName": { "value": "${AZURE_ENV_NAME}" },
    "namePrefix":      { "value": "${JR_NAME_PREFIX=jr}" },
    "locationApp":     { "value": "${AZURE_LOCATION=indonesiacentral}" },
    "locationAi":      { "value": "${AZURE_AI_LOCATION=eastus2}" },
    "locationVision":  { "value": "${AZURE_VISION_LOCATION=eastus}" },
    "locationSearch":  { "value": "${AZURE_SEARCH_LOCATION=southeastasia}" },
    "owner":           { "value": "${JR_OWNER}" },
    "principalId":     { "value": "${AZURE_PRINCIPAL_ID}" },
    "principalType":   { "value": "${AZURE_PRINCIPAL_TYPE=User}" },
    "ciPrincipalId":   { "value": "${JR_CI_PRINCIPAL_ID=}" },
    "mcpApiKey":       { "value": "${JR_MCP_API_KEY}" },
    "chatCapacity":        { "value": "${JR_CHAT_CAPACITY=200}" },
    "judgeCapacity":       { "value": "${JR_JUDGE_CAPACITY=150}" },
    "imageGpt2Capacity":   { "value": "${JR_IMAGE_GPT2_CAPACITY=5}" },
    "imageModelDefault":   { "value": "${JR_IMAGE_MODEL_DEFAULT=gpt-image-2}" },
    "deployImageFlare":    { "value": "${JR_DEPLOY_IMAGE_FLARE=true}" },
    "deployImageFlux":     { "value": "${JR_DEPLOY_IMAGE_FLUX=true}" },
    "deployImageKontext":  { "value": "${JR_DEPLOY_IMAGE_KONTEXT=false}" },
    "deployImageMini":     { "value": "${JR_DEPLOY_IMAGE_MINI=false}" },
    "deployImageGpt15":    { "value": "${JR_DEPLOY_IMAGE_GPT15=false}" },
    "deployImageMai":      { "value": "${JR_DEPLOY_IMAGE_MAI=false}" },
    "chatReasoningEffort":     { "value": "${CHAT_REASONING_EFFORT=xhigh}" },
    "judgeReasoningEffort":    { "value": "${JUDGE_REASONING_EFFORT=high}" },
    "fallbackReasoningEffort": { "value": "${FALLBACK_REASONING_EFFORT=high}" },
    "judgeBorderlineMargin":   { "value": "${JUDGE_BORDERLINE_MARGIN=8}" },
    "webExists":       { "value": "${SERVICE_WEB_RESOURCE_EXISTS=false}" },
    "apiExists":       { "value": "${SERVICE_API_RESOURCE_EXISTS=false}" },
    "mcpExists":       { "value": "${SERVICE_MCP_RESOURCE_EXISTS=false}" }
  }
}
```

Defaults mirror the "Deploy by default" column in 00. `JR_DEPLOY_IMAGE_GPT15` replaces `JR_DEPLOY_IMAGE_FALLBACK`, `JR_DEPLOY_IMAGE_MAI` replaces `JR_DEPLOY_MAI_FALLBACK`, `JR_IMAGE_GPT2_CAPACITY` replaces `JR_IMAGE_CAPACITY`. Set an engine flag to `false` if section 4.2 of [02](02-prerequisites-and-subscription.md#42-eastus2-foundry-models-content-safety) found no capacity or no access.

`${VAR=default}` substitution is azd syntax ([env vars in infra files](https://learn.microsoft.com/azure/developer/azure-developer-cli/manage-environment-variables#use-environment-variables-in-infrastructure-files)). `SERVICE_<NAME>_RESOURCE_EXISTS` is set by azd after the first deploy and lets re-provision keep the deployed image instead of the placeholder.

### 5.2 `main.bicep` skeleton

```bicep
targetScope = 'resourceGroup' // existing RG-RnD-JagaRupa (00-conventions)

@minLength(1)
@maxLength(7)   // keeps stjr{env}{token} <= 24 chars
param environmentName string
param namePrefix string = 'jr'
param locationApp string = 'indonesiacentral'   // tier 1
param locationAi string = 'eastus2'             // tier 2: Foundry, models, Content Safety
param locationVision string = 'eastus'          // tier 2: Vision embeddings + Read
param locationSearch string = 'southeastasia'   // tier 3: AI Search + Foundry IQ
param owner string
param principalId string = ''
@allowed(['User', 'ServicePrincipal'])
param principalType string = 'User'
param ciPrincipalId string = ''
@secure()
param mcpApiKey string
param chatCapacity int = 200               // chat (gpt-6-luna), K TPM
param judgeCapacity int = 150              // vision-judge (gpt-6-sol), K TPM
param imageGpt2Capacity int = 5            // gpt-image-2 default quota 5 to 9 req/min: plan for 5
param imageModelDefault string = 'gpt-image-2'
param deployImageFlare bool = true         // gpt-image-2.5-flare (eastus2 availability UNVERIFIED)
param deployImageFlux bool = true          // FLUX.2-pro (no built-in content filter)
param deployImageKontext bool = false      // FLUX.1-Kontext-pro
param deployImageMini bool = false         // gpt-image-1-mini (ACCESS)
param deployImageGpt15 bool = false        // gpt-image-1.5 (ACCESS, retires 2026-12-16)
param deployImageMai bool = true           // MAI-Image-2.6-Flash on ai-jr-eus-* (PREVIEW)
// Reasoning effort (00, user decision 2026-09-29): Luna always xhigh; Sol ceiling is high (xhigh and max are not allowed)
@allowed(['xhigh'])
param chatReasoningEffort string = 'xhigh'          // CHAT_REASONING_EFFORT, chat (gpt-6-luna)
@allowed(['low', 'medium', 'high'])
param judgeReasoningEffort string = 'high'          // JUDGE_REASONING_EFFORT, vision-judge (gpt-6-sol)
@allowed(['low', 'medium', 'high'])
param fallbackReasoningEffort string = 'high'       // FALLBACK_REASONING_EFFORT, chat-fallback (gpt-6-sol)
@minValue(0)
param judgeBorderlineMargin int = 8                 // JUDGE_BORDERLINE_MARGIN, rubric points around the pass threshold
param webExists bool = false
param apiExists bool = false
param mcpExists bool = false

var token = toLower(uniqueString(subscription().id, environmentName))

// Selectable image engines (00-conventions, research 22 section 5.1). One entry per engine; `enabled` comes from JR_DEPLOY_IMAGE_*.
// account: 'ai' = ai-jr-eus2-* (foundry.bicep), 'vision' = ai-jr-eus-* (vision.bicep). provider selects the api adapter (22 section 4.2).
var imageEngines = [
  { engineId: 'gpt-image-2',            name: 'image-gpt2',     model: 'gpt-image-2',            format: 'OpenAI',            version: '2026-04-21', capacity: imageGpt2Capacity, rpm: 5,  provider: 'aoai', account: 'ai',     enabled: true }
  { engineId: 'gpt-image-2.5-flare',    name: 'image-flare',    model: 'gpt-image-2.5-flare',    format: 'OpenAI',            version: '2026-09-08', capacity: 5,  rpm: 5,  provider: 'aoai', account: 'ai',     enabled: deployImageFlare }
  { engineId: 'FLUX.2-pro',             name: 'image-flux',     model: 'FLUX.2-pro',             format: 'Black Forest Labs', version: '1',          capacity: 1,  rpm: 15, provider: 'bfl',  account: 'ai',     enabled: deployImageFlux }     // format UNVERIFIED
  { engineId: 'FLUX.1-Kontext-pro',     name: 'image-kontext',  model: 'FLUX.1-Kontext-pro',     format: 'Black Forest Labs', version: '1',          capacity: 1,  rpm: 6,  provider: 'bfl',  account: 'ai',     enabled: deployImageKontext }  // format UNVERIFIED
  { engineId: 'gpt-image-1-mini',       name: 'image-mini',     model: 'gpt-image-1-mini',       format: 'OpenAI',            version: '2025-10-06', capacity: 5,  rpm: 5,  provider: 'aoai', account: 'ai',     enabled: deployImageMini }
  { engineId: 'gpt-image-1.5',          name: 'image-gpt15',    model: 'gpt-image-1.5',          format: 'OpenAI',            version: '2025-12-16', capacity: 5,  rpm: 5,  provider: 'aoai', account: 'ai',     enabled: deployImageGpt15 }
  { engineId: 'MAI-Image-2.6-Flash',    name: 'image-mai',      model: 'MAI-Image-2.6-Flash',    format: 'Microsoft',         version: '2026-07-31', capacity: 1,  rpm: 6,  provider: 'mai',  account: 'vision', enabled: deployImageMai }
]
var enabledImageEngines = filter(imageEngines, e => e.enabled)
var tags = { 'azd-env-name': environmentName, app: namePrefix, owner: owner, costCenter: 'hackathon' }

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${namePrefix}-${environmentName}'
  location: locationApp
  tags: tags
}

module monitoring 'modules/monitoring.bicep' = { scope: rg, name: 'monitoring', params: { location: locationApp, namePrefix: namePrefix, env: environmentName, tags: tags } }
module identity   'modules/identity.bicep'   = { scope: rg, name: 'identity',   params: { location: locationApp, namePrefix: namePrefix, tags: tags } }
module registry   'modules/registry.bicep'   = { scope: rg, name: 'registry',   params: { location: locationApp, name: 'cr${namePrefix}${environmentName}${token}', tags: tags } }
module storage    'modules/storage.bicep'    = { scope: rg, name: 'storage',    params: { location: locationApp, name: 'st${namePrefix}${environmentName}${token}', tags: tags } }
module cosmos     'modules/cosmos.bicep'     = { scope: rg, name: 'cosmos',     params: { location: locationApp, name: 'cosmos-${namePrefix}-${environmentName}', tags: tags } }
module keyvault   'modules/keyvault.bicep'   = { scope: rg, name: 'keyvault',   params: { location: locationApp, name: 'kv-${namePrefix}-${environmentName}-${take(token, 5)}', mcpApiKey: mcpApiKey, purgeProtection: environmentName == 'pilot', tags: tags } }
module acaEnv     'modules/aca-env.bicep'    = { scope: rg, name: 'aca-env',    params: { location: locationApp, name: 'cae-${namePrefix}-${environmentName}', logAnalyticsId: monitoring.outputs.logAnalyticsId, tags: tags } }

module foundry 'modules/foundry.bicep' = { scope: rg, name: 'foundry', params: { location: locationAi,     name: 'ai-${namePrefix}-eus2-${token}', projectName: 'proj-${namePrefix}-${environmentName}', chatCapacity: chatCapacity, judgeCapacity: judgeCapacity, imageEngines: imageEngines, tags: tags } }
module vision  'modules/vision.bicep'  = { scope: rg, name: 'vision',  params: { location: locationVision, name: 'ai-${namePrefix}-eus-${token}', imageEngines: imageEngines, tags: tags } }
module search  'modules/search.bicep'  = { scope: rg, name: 'search',  params: { location: locationSearch, name: 'srch-${namePrefix}-${environmentName}-${token}', tags: tags } }

// RBAC (ARM + Cosmos data plane) before apps so KV refs and ACR pulls work on first revision; see doc 04
module rbac 'modules/rbac/all.bicep' = { scope: rg, name: 'rbac', params: { /* principal IDs + resource names */ } }

module api 'modules/containerapp.bicep' = {
  scope: rg
  name: 'ca-api'
  dependsOn: [ rbac ]
  params: {
    name: 'ca-${namePrefix}-api', serviceName: 'api', location: locationApp, tags: tags, exists: apiExists
    environmentId: acaEnv.outputs.id, registryServer: registry.outputs.loginServer
    identityId: identity.outputs.apiId, identityClientId: identity.outputs.apiClientId
    cpu: '1.0', memory: '2Gi', minReplicas: 1, maxReplicas: 1, targetPort: 8000, external: true
    env: [ /* catalog in doc 04 section 4 */ ]
    keyVaultSecrets: [ { name: 'mcp-api-key', url: '${keyvault.outputs.uri}secrets/mcp-api-key' } ]
  }
}
// web (0.5 / 1Gi, min 1) and mcp (0.5 / 1Gi, min 1) follow the same pattern

// Image engine outputs become azd env values and api settings (doc 04 section 4, research 22 section 5.2)
output IMAGE_MODELS_ENABLED string = join(map(enabledImageEngines, e => e.engineId), ',')
output IMAGE_MODEL_DEFAULT string = imageModelDefault   // preprovision fails if it is not in IMAGE_MODELS_ENABLED
output IMAGE_DEPLOYMENTS string = string(toObject(enabledImageEngines, e => e.engineId, e => e.name))
output IMAGE_ENDPOINTS string = string(toObject(enabledImageEngines, e => e.engineId, e => e.provider == 'mai'
  ? vision.outputs.servicesEndpoint                          // https://ai-jr-eus-*.services.ai.azure.com
  : (e.provider == 'bfl' ? foundry.outputs.endpoint : '${foundry.outputs.openAiEndpoint}openai/v1/')))
output IMAGE_RATE_LIMITS_RPM string = join(map(enabledImageEngines, e => '${e.engineId}=${e.rpm}'), ',')

// Reasoning effort and judge escalation become api settings (doc 04 section 4); the api re-validates them at startup
output CHAT_REASONING_EFFORT string = chatReasoningEffort
output JUDGE_REASONING_EFFORT string = judgeReasoningEffort
output FALLBACK_REASONING_EFFORT string = fallbackReasoningEffort
output JUDGE_BORDERLINE_MARGIN int = judgeBorderlineMargin

// other outputs: section 6
```

### 5.3 Foundry resource, project, guardrail and model deployments (`foundry.bicep`)

```bicep
param location string            // eastus2
param name string                // ai-jr-eus2-{token}
param projectName string         // proj-jr-{env}
param tags object
param textSku string = 'GlobalStandard'   // 'DataZoneStandard' (US) for a pilot (doc 21); GPT-6 has no Regional Standard
// Capacities are proposals set in main.parameters.json (00-conventions). Text/embeddings: thousands of TPM.
param chatCapacity int = 200              // JR_CHAT_CAPACITY
param judgeCapacity int = 150             // JR_JUDGE_CAPACITY
// Image engines: array built in main.bicep; only enabled entries with account == 'ai' are deployed here.
// gpt-image-2 default quota is 5 to 9 requests/min depending on the Learn page; gpt-image-2.5-* is 5 RPM at every tier;
// FLUX and MAI capacity is in units (1 unit = the RPM in the table). Image capacity unit UNVERIFIED, check `az cognitiveservices usage list -l eastus2`.
param imageEngines array
var textDeployments = [
  { name: 'chat',          model: 'gpt-6-luna',             format: 'OpenAI', version: '2026-09-22', sku: textSku,          capacity: chatCapacity }
  { name: 'vision-judge',  model: 'gpt-6-sol',              format: 'OpenAI', version: '2026-09-22', sku: textSku,          capacity: judgeCapacity }
  { name: 'chat-fallback', model: 'gpt-6-sol',              format: 'OpenAI', version: '2026-09-22', sku: textSku,          capacity: 100 }
  // Foundry IQ does not support GPT-6 as a KB model: kb-umkm-playbook points here, not at `chat`
  { name: 'kb-model',      model: 'gpt-5.6-luna',           format: 'OpenAI', version: '2026-07-09', sku: 'GlobalStandard', capacity: 50 }
  { name: 'embed',         model: 'text-embedding-3-large', format: 'OpenAI', version: '1',          sku: textSku,          capacity: 100 }
]
var imageDeployments = map(filter(imageEngines, e => e.enabled && e.account == 'ai'), e => {
  name: e.name, model: e.model, format: e.format, version: e.version, sku: 'GlobalStandard', capacity: e.capacity
})
var deployments = concat(textDeployments, imageDeployments)

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: name
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    allowProjectManagement: true        // required for Foundry projects
    customSubDomainName: name           // required for Entra ID auth
    disableLocalAuth: true              // keyless
    publicNetworkAccess: 'Enabled'
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: projectName
  location: location
  identity: { type: 'SystemAssigned' }  // used for Foundry IQ (KB MCP) and connections
  properties: { displayName: projectName, description: 'JagaRupa ${projectName}' }
}

// Empty blocklist shells so the guardrail can reference them; items are loaded by postprovision
resource blocklists 'Microsoft.CognitiveServices/accounts/raiBlocklists@2025-06-01' = [for bl in ['jr-id-terms', 'jr-brand-banned']: {
  parent: account
  name: bl
  properties: { description: 'Managed by postprovision from infra/data/blocklists/${bl}.txt' }
}]

resource guardrail 'Microsoft.CognitiveServices/accounts/raiPolicies@2025-06-01' = {
  parent: account
  name: 'jr-guardrail'
  dependsOn: [ blocklists ]
  properties: {
    basePolicyName: 'Microsoft.DefaultV2'
    mode: 'Blocking'
    contentFilters: [
      { name: 'Hate',     severityThreshold: 'Low',    blocking: true, enabled: true, source: 'Prompt' }
      { name: 'Hate',     severityThreshold: 'Low',    blocking: true, enabled: true, source: 'Completion' }
      { name: 'Violence', severityThreshold: 'Medium', blocking: true, enabled: true, source: 'Prompt' }
      { name: 'Jailbreak', blocking: true, enabled: true, source: 'Prompt' }
      // full list and thresholds: research/technical/13-guardrails-and-safety.md
    ]
    customBlocklists: [
      { blocklistName: 'jr-id-terms',     blocking: true, source: 'Prompt' }
      { blocklistName: 'jr-id-terms',     blocking: true, source: 'Completion' }
      { blocklistName: 'jr-brand-banned', blocking: true, source: 'Prompt' }
      { blocklistName: 'jr-brand-banned', blocking: true, source: 'Completion' }
    ]
  }
}

@batchSize(1)   // serial: parallel deployments on one account conflict
resource modelDeployments 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [for d in deployments: {
  parent: account
  name: d.name
  dependsOn: [ guardrail ]
  sku: { name: d.sku, capacity: d.capacity }
  properties: {
    model: { format: d.format, name: d.model, version: d.version }   // 'OpenAI', 'Black Forest Labs' (FLUX, UNVERIFIED)
    raiPolicyName: 'jr-guardrail'       // whether it attaches to FLUX deployments is UNVERIFIED; FLUX outputs always go through Content Safety in api
    versionUpgradeOption: 'OnceNewDefaultVersionAvailable'
  }
}]

output id string = account.id
output name string = account.name
output endpoint string = 'https://${name}.cognitiveservices.azure.com/'
output openAiEndpoint string = 'https://${name}.openai.azure.com/'
output projectEndpoint string = 'https://${name}.services.ai.azure.com/api/projects/${projectName}'
output projectId string = project.id
output projectPrincipalId string = project.identity.principalId
```

Sources: [upgrade Azure OpenAI to Foundry (Bicep, `allowProjectManagement`)](https://learn.microsoft.com/azure/foundry/how-to/upgrade-azure-openai), [project Bicep with system identity](https://learn.microsoft.com/azure/foundry/how-to/configure-capability-settings), [raiPolicies template reference](https://learn.microsoft.com/azure/templates/microsoft.cognitiveservices/accounts/raipolicies), [deployments template reference](https://learn.microsoft.com/azure/templates/microsoft.cognitiveservices/accounts/deployments).

Flags:

- **UNVERIFIED:** model `version` strings are pinned from 00 (`gpt-6-luna` / `gpt-6-sol` 2026-09-22, `gpt-5.6-luna` 2026-07-09, `gpt-image-2` 2026-04-21, `gpt-image-2.5-flare` 2026-09-08, confirmed as the deployable eastus2 version); confirm them and the capacity unit for image models with `az cognitiveservices account list-models -n <acct> -g <rg>` on day 0.
- **UNVERIFIED:** `model.format` for FLUX (`Black Forest Labs` assumed); read the `format` column recorded in [02 section 4.2](02-prerequisites-and-subscription.md#42-eastus2-foundry-models-content-safety) and fix the `imageEngines` entry if it differs. `gpt-image-2.5-flare` is deployable in eastus2 as version 2026-09-08 (preflight 2026-09-30); disable the flag if the deployment fails.
- **UNVERIFIED:** exact `contentFilters` names accepted for image deployments and whether `raiPolicies` with API `2025-06-01` accepts the newer guardrail `action` field (present in `2025-12-01`+). Keep the minimal shape above; tune in the Foundry portal and export if needed.
- **UNVERIFIED:** whether ARM `raiBlocklists` (guardrail blocklists) are the same objects as Content Safety data-plane `text/blocklists` used by `api` in `text:analyze`. Postprovision writes items to both until confirmed.

### 5.3.1 Selectable image engines

The image model is a per-run user choice with a tenant default ([22 section 4](../research/technical/22-model-selection.md#4-selectable-image-engine-design)); Bicep only decides which engines exist. Every enabled entry of `imageEngines` becomes one deployment; the api reads `IMAGE_MODELS_ENABLED`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS` and `IMAGE_RATE_LIMITS_RPM` (section 6) and never hard-codes a deployment name.

| Engine id | Deployment | Model | `model.format` | Account | Flag (default) |
|---|---|---|---|---|---|
| `gpt-image-2` | `image-gpt2` | `gpt-image-2` 2026-04-21 | `OpenAI` | `ai-jr-eus2-*` | always on |
| `gpt-image-2.5-flare` | `image-flare` | `gpt-image-2.5-flare` 2026-09-08 | `OpenAI` | `ai-jr-eus2-*` | `JR_DEPLOY_IMAGE_FLARE` (`true`) |
| `FLUX.2-pro` | `image-flux` | `FLUX.2-pro` 1 | `Black Forest Labs` (**UNVERIFIED**) | `ai-jr-eus2-*` | `JR_DEPLOY_IMAGE_FLUX` (`true`) |
| `FLUX.1-Kontext-pro` | `image-kontext` | `FLUX.1-Kontext-pro` 1 | `Black Forest Labs` (**UNVERIFIED**) | `ai-jr-eus2-*` | `JR_DEPLOY_IMAGE_KONTEXT` (`false`) |
| `gpt-image-1-mini` | `image-mini` | `gpt-image-1-mini` 2025-10-06 | `OpenAI` | `ai-jr-eus2-*` | `JR_DEPLOY_IMAGE_MINI` (`false`, ACCESS) |
| `gpt-image-1.5` | `image-gpt15` | `gpt-image-1.5` 2025-12-16 | `OpenAI` | `ai-jr-eus2-*` | `JR_DEPLOY_IMAGE_GPT15` (`false`, ACCESS, retires 2026-12-16) |
| `MAI-Image-2.6-Flash` | `image-mai` | `MAI-Image-2.6-Flash` 2026-07-31 | `Microsoft` | `ai-jr-eus-*` | `JR_DEPLOY_IMAGE_MAI` (`true`, **PREVIEW**) |

MAI-Image is not offered in eastus2 (see [21](../research/technical/21-region-placement.md#21-foundry-models-safety-evaluation)), so `vision.bicep` deploys the `account == 'vision'` entries through the AVM `deployments` param and, when any exist, adds a copy of `jr-guardrail` and the blocklist shells to `ai-jr-eus-*` (native `raiPolicies` / `raiBlocklists` children, same body as 5.3):

```bicep
param imageEngines array
var visionEngines = filter(imageEngines, e => e.enabled && e.account == 'vision')

// AVM account module param
deployments: map(visionEngines, e => {
  name: e.name                                        // image-mai
  model: { format: e.format, name: e.model, version: e.version }   // 'Microsoft', 'MAI-Image-2.6-Flash', '2026-07-31'
  sku: { name: 'GlobalStandard', capacity: e.capacity }
  raiPolicyName: 'jr-guardrail'                       // replicated guardrail; attachment to MAI is UNVERIFIED
})

output servicesEndpoint string = 'https://${name}.services.ai.azure.com'
```

`id-jr-api` already holds Cognitive Services User on `ai-jr-eus-*` (A4), which covers MAI inference there. FLUX engines have no built-in content filter, so the api runs Content Safety image analysis on every FLUX output (drafts included) regardless of guardrail attachment ([05](05-deployment-runbook.md)).

### 5.4 AI Search with semantic ranker and RBAC only (`search.bicep`)

```bicep
module search 'br/public:avm/res/search/search-service:0.13.0' = {
  name: 'search'
  params: {
    name: name                      // srch-jr-{env}-{token}
    location: location              // southeastasia
    tags: tags
    sku: 'basic'
    replicaCount: 1
    partitionCount: 1
    semanticSearch: 'free'
    disableLocalAuth: true          // RBAC only, no admin/query keys; do not also set authOptions
    publicNetworkAccess: 'Enabled'
    managedIdentities: { systemAssigned: true }   // for Blob knowledge source and Foundry model calls
  }
}
output id string = search.outputs.resourceId
output endpoint string = search.outputs.endpoint
output principalId string = search.outputs.systemAssignedMIPrincipalId!
```

Agentic retrieval billing plan: the ARM property `properties.knowledgeRetrieval` (`'free'` or `'standard'`) exists only in `Microsoft.Search/searchServices@2026-09-01-preview` (**PREVIEW**, [template reference](https://learn.microsoft.com/azure/templates/microsoft.search/searchservices)); AVM `0.13.0` deploys with `2025-05-01` and does not expose it. Keep the service default (free allowance) for the hackathon; if the paid plan is needed, `postprovision` sets it with `az rest --method patch` on the preview API.

Free tier cannot use a managed identity to call models; Basic is the minimum ([Foundry IQ FAQ](https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq)). Semantic ranker and agentic retrieval availability per region: [search regions](https://learn.microsoft.com/azure/search/search-region-support).

### 5.5 Cosmos DB serverless, local auth disabled (`cosmos.bicep`)

```bicep
var tenantContainers = ['tenants', 'brands', 'assets', 'runs', 'approvals', 'audit']

module cosmos 'br/public:avm/res/document-db/database-account:0.21.1' = {
  name: 'cosmos'
  params: {
    name: name                                 // cosmos-jr-{env}
    location: location                         // indonesiacentral
    tags: tags
    capacityMode: 'Serverless'
    disableLocalAuthentication: true           // Entra ID only
    disableKeyBasedMetadataWriteAccess: true
    zoneRedundant: zoneRedundant               // false for dev/demo; can only be set at creation for serverless
    failoverLocations: [ { locationName: location, failoverPriority: 0, isZoneRedundant: zoneRedundant } ]
    networkRestrictions: { publicNetworkAccess: 'Enabled', networkAclBypass: 'AzureServices', ipRules: [] }
    sqlDatabases: [ {
      name: 'jr'
      containers: concat(
        [for c in tenantContainers: { name: c, paths: ['/tenantId'] }],     // no throughput on serverless
        [ { name: 'events', paths: ['/runId'], defaultTtl: 604800 } ]    // SSE run events, TTL 7 days
      )
    } ]
    sqlRoleAssignments: [ /* see doc 04 section 3.2 */ ]
  }
}
```

Serverless is single-region, and zone redundancy for serverless can only be chosen at creation ([Cosmos reliability](https://learn.microsoft.com/azure/reliability/reliability-cosmos-db-nosql)). The AVM container submodule skips `throughput` when `capacityMode` is `Serverless`. `events` holds SSE run events for resumable streams (`Last-Event-ID` replay, partitioned by run); `defaultTtl` (seconds) removes them after 7 days, so no cleanup job is needed ([Cosmos TTL](https://learn.microsoft.com/azure/cosmos-db/time-to-live)).

### 5.6 Container Apps with user-assigned identity, ACR pull and Key Vault secret (`containerapp.bicep`)

```bicep
param name string
param serviceName string                // azd service name: web | api | mcp
param location string
param tags object
param exists bool
param environmentId string
param registryServer string             // crjr{env}{token}.azurecr.io
param identityId string                 // id-jr-{svc} resource ID
param identityClientId string
param cpu string
param memory string
param minReplicas int
param maxReplicas int
param targetPort int
param external bool = true
param env array = []
param keyVaultSecrets array = []        // [{ name, url }]
param corsOrigins array = []

// keep the image azd deployed; placeholder only on first provision
resource existingApp 'Microsoft.App/containerApps@2025-01-01' existing = if (exists) { name: name }
var image = exists ? existingApp!.properties.template.containers[0].image : 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'

module app 'br/public:avm/res/app/container-app:0.23.0' = {
  name: '${name}-app'
  params: {
    name: name
    location: location
    tags: union(tags, { 'azd-service-name': serviceName })
    environmentResourceId: environmentId
    workloadProfileName: 'Consumption'
    managedIdentities: { userAssignedResourceIds: [ identityId ] }
    registries: [ { server: registryServer, identity: identityId } ]   // AcrPull via UAMI, no admin user
    ingressExternal: external
    ingressTargetPort: targetPort
    ingressAllowInsecure: false
    corsPolicy: empty(corsOrigins) ? null : { allowedOrigins: corsOrigins, allowCredentials: true }
    scaleSettings: { minReplicas: minReplicas, maxReplicas: maxReplicas }
    secrets: [for s in keyVaultSecrets: { name: s.name, keyVaultUrl: s.url, identity: identityId }]
    containers: [ {
      name: 'main'
      image: image
      resources: { cpu: json(cpu), memory: memory }
      env: concat(env, [ { name: 'AZURE_CLIENT_ID', value: identityClientId } ])
    } ]
  }
}
output fqdn string = app.outputs.fqdn
output uri string = 'https://${app.outputs.fqdn}'
```

- ACR pull with a user-assigned identity needs `AcrPull` assigned **before** the first revision; `main.bicep` makes the apps depend on the RBAC module ([ACA managed identity image pull](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull)).
- Key Vault references use `keyVaultUrl` + `identity` (resource ID of the UAMI) and need `Key Vault Secrets User` ([manage secrets](https://learn.microsoft.com/azure/container-apps/manage-secrets#reference-secret-from-key-vault)).
- `ca-jr-api`: `minReplicas: 1`, `maxReplicas: 1` (in-memory run registry). `corsOrigins: [ web uri ]`. SSE needs no ingress change (resumable pattern, [17 section 2](../research/technical/17-platform-and-deploy.md#2-sse-and-long-running-image-jobs)).
- `ca-jr-mcp`: **external** ingress (`external: true`, HTTPS only) because Foundry Agent Service must reach it; every request except `/healthz` must carry the `x-api-key` header (value from Key Vault `mcp-api-key`, checked in server middleware). `api` calls the same public FQDN. Pilot replaces the key with Entra / APIM ([11-security-hardening-for-pilot](11-security-hardening-for-pilot.md)).

## 6. Outputs consumed by azd

Every `output` of `main.bicep` becomes an azd env value (`azd env get-values`) that hooks and later `azd deploy` runs can read ([azd templates](https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-templates)).

| Output | Example | Used by |
|---|---|---|
| `AZURE_RESOURCE_GROUP` | `RG-RnD-JagaRupa` | hooks, CI |
| `AZURE_CONTAINER_REGISTRY_ENDPOINT` | `crjrdev<token>.azurecr.io` | azd deploy (required for `containerapp` host) |
| `AZURE_CONTAINER_REGISTRY_NAME` | `crjrdev<token>` | azd, CI |
| `AZURE_CONTAINER_ENVIRONMENT_NAME` | `cae-jr-dev` | azd |
| `AZURE_TENANT_ID` | `tenant().tenantId` | local dev |
| `AZURE_AI_ACCOUNT_NAME`, `AZURE_AI_ENDPOINT`, `AZURE_OPENAI_ENDPOINT`, `AZURE_AI_PROJECT_ENDPOINT`, `AZURE_AI_PROJECT_ID` | `https://ai-jr-eus2-<token>.services.ai.azure.com/api/projects/proj-jr-dev` | api, postprovision |
| `AZURE_VISION_ENDPOINT` | `https://ai-jr-eus-<token>.cognitiveservices.azure.com/` | api, mcp |
| `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT` | `gpt-image-2,gpt-image-2.5-flare,FLUX.2-pro,MAI-Image-2.6-Flash`, `gpt-image-2` | api settings (engine selector), preprovision check |
| `CHAT_REASONING_EFFORT`, `JUDGE_REASONING_EFFORT`, `FALLBACK_REASONING_EFFORT` | `xhigh`, `high`, `high` | api settings (effort per deployment, 00); api refuses Sol effort above `high` at startup |
| `JUDGE_BORDERLINE_MARGIN` | `8` | api settings (borderline-only escalation: when the first-pass Luna check escalates to the Sol `vision-judge` verdict) |
| `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM` | `{"gpt-image-2":"image-gpt2",...}`, `{"gpt-image-2":"https://ai-jr-eus2-<token>.openai.azure.com/openai/v1/",...}`, `gpt-image-2=5,FLUX.2-pro=15,...` | api settings, postprovision smoke test per engine |
| `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_NAME` | `https://srch-jr-dev-<token>.search.windows.net` | api, mcp, postprovision |
| `AZURE_COSMOS_ENDPOINT` | `https://cosmos-jr-dev.documents.azure.com:443/` | api, mcp |
| `AZURE_STORAGE_BLOB_ENDPOINT`, `AZURE_STORAGE_ACCOUNT_NAME` | `https://stjrdev<token>.blob.core.windows.net/` | api, mcp, postprovision |
| `AZURE_KEY_VAULT_ENDPOINT`, `AZURE_KEY_VAULT_NAME` | `https://kv-jr-dev-xxxxx.vault.azure.net/` | postprovision (read `mcp-api-key`), rotation |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | `InstrumentationKey=...;IngestionEndpoint=...` | local dev (not a secret, [App Insights connection strings](https://learn.microsoft.com/azure/azure-monitor/app/connection-strings)) |
| `SERVICE_WEB_URI`, `SERVICE_API_URI`, `SERVICE_MCP_URI` | `https://ca-jr-api.<hash>.indonesiacentral.azurecontainerapps.io` | CORS, smoke tests, MCP connection target |
| `AZURE_API_IDENTITY_CLIENT_ID`, `AZURE_MCP_IDENTITY_CLIENT_ID` | GUID | diagnostics |

The full per-app runtime env catalog is in [04 section 4](04-identity-rbac-config-secrets.md#4-environment-variable-catalog).

## 7. What is NOT in Bicep, and which hook creates it

| Object | Plane / API | Why not Bicep | Created by | Idempotency |
|---|---|---|---|---|
| Search index `assets-idx` | Search data plane `PUT /indexes/assets-idx?api-version=2026-04-01` | No ARM type for indexes | `postprovision.py` step 3 from `infra/search/assets-idx.json` | `PUT` create-or-update; breaking field changes need drop + reindex (guarded by a `--recreate-index` flag) |
| Knowledge source `ks-playbooks` (Blob `playbooks`, `ResourceId=` connection, managed identity) | Search data plane `PUT /knowledgesources/ks-playbooks?api-version=2026-08-01-preview` (**PREVIEW**) | Foundry IQ objects exist only in the Search data plane; **no ARM/Bicep support** (verified 2026-09-29: the only `Microsoft.Search` child types in the template reference are `privateEndpointConnections`, `sharedPrivateLinkResources`, `networkSecurityPerimeterConfigurations`) | step 4 | `PUT`; generated index/indexer/skillset are owned by the KS |
| Knowledge base `kb-umkm-playbook` (model `kb-model` = `gpt-5.6-luna`, because Foundry IQ does not support GPT-6 as a KB model; embeddings `embed`, extractive, effort `low`) | `PUT /knowledgebases/kb-umkm-playbook?api-version=2026-08-01-preview` (**PREVIEW**) | same | step 5 | `PUT` |
| Guardrail blocklist **items** for `jr-id-terms`, `jr-brand-banned` | ARM `accounts/raiBlocklists/{bl}/raiBlocklistItems` (batch) and Content Safety data plane `text/blocklists/{bl}:addOrUpdateBlocklistItems` | Term lists change often and should not force an infra redeploy; the blocklist **shells** and `jr-guardrail` are in Bicep because deployments reference them | step 2 from `infra/data/blocklists/*.txt` | upsert by item ID = hash(term) |
| Foundry project connection `jr-mcp` (MCP server, `CustomKeys`, header `x-api-key`) | ARM `accounts/projects/connections` | Would put the API key into the deployment body; kept in the hook that reads it from Key Vault | step 6 via `az rest PUT` | `PUT`; re-run after key rotation |
| Foundry project connection `jr-kb-playbook-mcp` (`RemoteTool`, `ProjectManagedIdentity`, audience `https://search.azure.com/`, target KB MCP URL) | ARM `accounts/projects/connections?api-version=2025-10-01-preview` (**PREVIEW**) | Preview API version; depends on KB existing | step 6 | `PUT` |
| Foundry prompt agent "Ask the brand book" (`chat` deployment, or `kb-model` if Agent Service does not yet accept GPT-6 (**UNVERIFIED**); MCP tool `knowledge_base_retrieve` via `jr-kb-playbook-mcp`) | Foundry Agents data plane (`azure-ai-projects` SDK, `create_version`) | Agents are data plane | step 7 | create new version only if the definition hash changed |
| Seed brand book files in `playbooks` | Blob data plane | Content, not infra | step 1 (optional `--seed`) | overwrite by name |

Agent and connection names above (`jr-mcp`, `jr-kb-playbook-mcp`, agent name) are **proposed**; they are not yet in 00-conventions.

### 7.1 `preprovision` (runs before Bicep)

1. `az account show` and `azd env get-values`; fail fast if `JR_OWNER` is empty.
2. If `JR_MCP_API_KEY` is unset, generate one (`openssl rand -hex 32`) and `azd env set JR_MCP_API_KEY ...`. It is passed as a `@secure()` param and written to Key Vault as `mcp-api-key` (stored locally in `.azure/<env>/.env`, which is gitignored; in CI it comes from a GitHub secret).
3. Register providers if needed: `Microsoft.App`, `Microsoft.CognitiveServices`, `Microsoft.Search`, `Microsoft.DocumentDB`, `Microsoft.ContainerRegistry`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Insights`.
4. Quota check: `az cognitiveservices usage list -l $AZURE_AI_LOCATION` for each model in the deployments table (`gpt-6-luna`, `gpt-6-sol`, `gpt-5.6-luna`, `text-embedding-3-large`); warn if below capacity. For `gpt-image-2`, fail if the available quota is below `JR_IMAGE_GPT2_CAPACITY` (default 5 req/min) and print the quota-increase link (subscription steps in [02-prerequisites-and-subscription](02-prerequisites-and-subscription.md)). For every other image engine whose `JR_DEPLOY_IMAGE_*` flag is `true` (MAI checked in `$AZURE_VISION_LOCATION`), fail if its capacity is 0 and tell the operator to set the flag to `false`. Fail if `JR_IMAGE_MODEL_DEFAULT` is not an enabled engine. Fail if `CHAT_REASONING_EFFORT` is not `xhigh` or if `JUDGE_REASONING_EFFORT` / `FALLBACK_REASONING_EFFORT` is above `high` (`xhigh` or `max`), before Bicep's `@allowed` check would reject it with a less readable error.
5. Soft-deleted Key Vault / Cognitive Services with the same name: print `az keyvault purge` / `az cognitiveservices account purge` hints (common after `azd down` without `--purge`).

### 7.2 `postprovision.py` (runs after Bicep, as the deployer or CI identity)

0. Wait for RBAC: retry a cheap data-plane call on each endpoint (Search `GET /servicestats`, Foundry `GET deployments`, Cosmos read db) with backoff up to 5 minutes; role propagation takes minutes (see [10-troubleshooting](10-troubleshooting.md)).
1. (optional) upload seed brand books to `playbooks`.
2. Blocklist items (both planes, see flag in 5.3).
3. `PUT` index `assets-idx`.
4. `PUT` knowledge source `ks-playbooks`; poll ingestion status.
5. `PUT` knowledge base `kb-umkm-playbook`.
6. Read `mcp-api-key` from Key Vault; `PUT` project connections `jr-mcp` and `jr-kb-playbook-mcp`.
7. Create or update the prompt agent.
8. Smoke tests (full list in [07-verification-and-smoke-tests](07-verification-and-smoke-tests.md)): one chat call on `chat`, one call on `vision-judge`, one image generate per enabled engine (`image-gpt2`, `image-flare`, `image-flux`, `image-mai`, ...) only with `--smoke-image` (each consumes 1 of that engine's few req/min; FLUX output goes through Content Safety image analysis), one Search query, one KB retrieve (`minimal` effort), `GET /healthz` on each Container App (after `azd deploy`; skipped on first provision).

Cross-region Foundry IQ (KB in southeastasia calling models in eastus2, prompt agent in eastus2 calling KB in southeastasia) is **UNVERIFIED**; step 5 and 7 failures should print the fallback from [21 section 10](../research/technical/21-region-placement.md#10-fallbacks).

## 8. Idempotency and what-if

- Bicep is declarative and incremental: re-running `azd provision` converges. Role assignment names are `guid(scope, principalId, roleDefinitionId)` so re-runs do not duplicate ([04](04-identity-rbac-config-secrets.md)).
- **Preview before apply:** `azd provision --preview` runs an ARM what-if for the subscription deployment and lists create/modify/delete. Run it on every PR (see [06-cicd-github-actions](06-cicd-github-actions.md)).
- Direct equivalent: `az deployment sub what-if -l indonesiacentral -f infra/main.bicep -p infra/main.parameters.json` (after `azd env get-values` exports the substitutions).
- azd caches deployment state and can skip an unchanged provision; use `azd provision --no-state` to force a full Bicep deployment (for example after manual portal drift) ([azd reference](https://learn.microsoft.com/azure/developer/azure-developer-cli/reference)).
- Traps:
  - Container images reset to the placeholder on re-provision unless `SERVICE_<NAME>_RESOURCE_EXISTS` is wired (section 5.6).
  - Model deployments: changing `capacity` is an in-place update; changing `model.version` or `sku.name` can recreate the deployment. Deploy serially (`@batchSize(1)`).
  - Cosmos: `capacityMode` and serverless zone redundancy cannot change after creation.
  - Key Vault and Cognitive Services soft delete: `azd down --purge` for throwaway envs; purge protection makes `pilot` vault names unrecoverable for 90 days.
  - Search `sku` and `semanticSearch` changes are in-place; tier changes (basic to standard) are not supported, a new service is required.
  - `newGuid()` or `utcNow()` in names would break idempotency; not used.
- Hooks are idempotent by construction (`PUT` create-or-update, hash-gated agent versions).

## 9. Naming and tagging

- Names are exactly those in 00-conventions, built from `namePrefix`, `environmentName` and `token = uniqueString(subscription().id, environmentName)` (13 chars). Length limits honoured: storage (24, alphanumeric), ACR (5 to 50, alphanumeric), Key Vault (24, hence `take(token, 5)`), Cognitive Services custom subdomain (globally unique). `environmentName` is capped at 7 chars.
- Tags on every resource: `azd-env-name`, `app` (= `namePrefix`, so `jr`), `owner`, `costCenter: 'hackathon'`. Container Apps add `azd-service-name`. Pass `tags` into every module; AVM modules accept a `tags` param.
- Optional guardrail: an Azure Policy "Require a tag on resources" assignment at RG scope for `owner` and `costCenter` (pilot).

## 10. Open issues and inconsistencies

- **mcp ingress (resolved):** external ingress + `x-api-key`, per updated 00-conventions. Foundry Agent Service in Basic setup can only reach a public MCP endpoint ([Foundry MCP tool](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)); a private endpoint needs a VNet-integrated environment and Foundry Standard setup (pilot, [11](11-security-hardening-for-pilot.md)).
- Research 17 proposed one shared identity; 00-conventions (one UAMI per app) wins and is used here and in 04.
- Research 21 uses `appLocation` style names and `brandbook/` container; this doc follows 00-conventions (`locationApp`, `playbooks`).
- **PREVIEW:** knowledge source/base API `2026-08-01-preview`, `RemoteTool` connections (`2025-10-01-preview`), vision vectorizers (not used).
- **UNVERIFIED:** model versions (incl. `gpt-image-2.5-*`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`) and image capacity unit; FLUX deployment `format` value (`Black Forest Labs` assumed); `gpt-image-2.5-*` availability in eastus2; `jr-guardrail` attachment to FLUX and MAI deployments; GPT-6 support in Foundry Agent Service; `raiBlocklists` vs Content Safety blocklists identity; cross-region Foundry IQ (spike S4).

## Sources

- azd schema (`azure.yaml`, hooks, services): https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-schema
- azd hooks: https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-extensibility
- azd env vars in infra files: https://learn.microsoft.com/azure/developer/azure-developer-cli/manage-environment-variables
- azd templates (outputs become env values): https://learn.microsoft.com/azure/developer/azure-developer-cli/azd-templates
- AVM Bicep index: https://azure.github.io/Azure-Verified-Modules/indexes/bicep/bicep-resource-modules/
- AVM source: https://github.com/Azure/bicep-registry-modules/tree/main/avm (module params checked on `main`, 2026-09-29)
- Foundry Bicep (`allowProjectManagement`, `customSubDomainName`, `disableLocalAuth`): https://learn.microsoft.com/azure/foundry/how-to/upgrade-azure-openai
- Foundry project Bicep: https://learn.microsoft.com/azure/foundry/how-to/configure-capability-settings
- raiPolicies template: https://learn.microsoft.com/azure/templates/microsoft.cognitiveservices/accounts/raipolicies
- Foundry IQ FAQ: https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq
- Connect Foundry IQ to agents: https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect
- MCP authentication in Foundry: https://learn.microsoft.com/azure/foundry/agents/how-to/mcp-authentication
- Search region support: https://learn.microsoft.com/azure/search/search-region-support
- Container Apps secrets and Key Vault references: https://learn.microsoft.com/azure/container-apps/manage-secrets
- Cosmos DB reliability (serverless zones): https://learn.microsoft.com/azure/reliability/reliability-cosmos-db-nosql
- Research inputs: [17](../research/technical/17-platform-and-deploy.md), [21](../research/technical/21-region-placement.md), [11](../research/technical/11-foundry-iq.md), [13](../research/technical/13-guardrails-and-safety.md), [14](../research/technical/14-multimodal-rag.md), [15](../research/technical/15-mcp-tools.md)

# 02. Prerequisites and subscription readiness

> Run everything here before the first `azd provision`. Names, regions and deployment names follow [00-conventions](00-conventions.md). Researched 2026-09-29 against Microsoft Learn. Tags: **PREVIEW**, **UNVERIFIED**.

Shell snippets are bash (macOS / Linux / WSL / Cloud Shell). Set these once per terminal:

```bash
export AZURE_SUBSCRIPTION_ID="<subscription-guid>"
export AZURE_ENV_NAME="dev"                     # dev | demo | pilot
export LOC_APP="indonesiacentral"
export LOC_AI="eastus2"
export LOC_VISION="eastus"
export LOC_SEARCH="swedencentral"

az login
az account set --subscription "$AZURE_SUBSCRIPTION_ID"
azd auth login
```

## 1. Tools

| Tool | Version | Why | Install / check |
|---|---|---|---|
| Azure CLI (`az`) | Latest; minimum **2.51.0** (quota commands) ([Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/automate-quota-deployments)) | Checks in this doc, `az rest`, Bicep | `brew install azure-cli`; `az version`; `az upgrade` |
| Azure Developer CLI (`azd`) | Latest stable; at least **1.22.1** if you use `azd ai` extensions ([Learn](https://learn.microsoft.com/azure/foundry/fine-tuning/fine-tune-cli)) | `azd provision`, `azd deploy`, hooks, `azd pipeline config` | `brew tap azure/azd && brew install azd` or `curl -fsSL https://aka.ms/install-azd.sh \| bash`; `azd version` ([install azd](https://learn.microsoft.com/azure/developer/azure-developer-cli/install-azd)) |
| Bicep CLI | Latest (AVM modules track recent Bicep features) | Compile `infra/main.bicep` | `az bicep install && az bicep upgrade`; `az bicep version` ([install Bicep](https://learn.microsoft.com/azure/azure-resource-manager/bicep/install)) |
| Docker (Desktop or Engine with buildx) | Current stable, `linux/amd64` builds | `azd deploy` builds `web`, `api`, `mcp` images locally | `docker version`; on Apple Silicon build with `--platform linux/amd64` (ACA and Foundry MCP need amd64, doc 15). Alternative: azd remote build in ACR (**UNVERIFIED** for this template) |
| Node.js | 22 LTS | `web` (Next.js) build and lint | `node -v` |
| Python + uv | Python 3.12, `uv` latest | `api` and `mcp` builds, postprovision scripts | `python3 --version`; `brew install uv`; `uv --version` |
| GitHub CLI (`gh`) | Latest 2.x | Repo, secrets, `azd pipeline config` helper | `brew install gh`; `gh auth status` |
| jq | 1.6+ | Parsing CLI output in scripts | `brew install jq` |

Pinned app libraries (from docs 12 and 15, for reference): `agent-framework==1.19.0`, `mcp==2.2.*` in the MCP container only.

## 2. Azure permissions

| Who | Minimum role | Scope | Why |
|---|---|---|---|
| Person running `azd provision` | **Owner**, or **Contributor** + **Role Based Access Control Administrator** (or **User Access Administrator**) | Subscription (Bicep creates `RG-RnD-JagaRupa` at subscription scope) | Creates resources and the role assignments for `id-jr-api`, `id-jr-mcp`, `id-jr-web`, the Search identity and your own user |
| Same person, quota checks | **Cognitive Services Usages Reader** (or any role above) | **Subscription** (resource group scope does not authorize the Usages API) | `az cognitiveservices usage list`, Model Capacities API ([quota](https://learn.microsoft.com/azure/foundry/openai/how-to/quota)) |
| CI identity (GitHub Actions OIDC) | Same as the first row | Subscription | Pipeline runs `azd provision` with role assignments in Bicep |
| Person running `azd pipeline config` | Can create an Entra app registration and federated credential (default user setting, or Application Developer) | Entra tenant | Creates the OIDC identity (**UNVERIFIED** whether the event tenant allows app registrations) |

Role Based Access Control Administrator is the least privileged built-in role with `Microsoft.Authorization/roleAssignments/write`; prefer it with a condition that limits assignable roles ([delegate role assignments with conditions](https://learn.microsoft.com/azure/role-based-access-control/delegate-role-assignments-portal)).

Check what you have:

```bash
ME=$(az ad signed-in-user show --query id -o tsv)
az role assignment list --assignee "$ME" \
  --scope "/subscriptions/$AZURE_SUBSCRIPTION_ID" \
  --include-inherited --include-groups \
  --query "[].roleDefinitionName" -o tsv | sort -u
```

Pass: output contains `Owner`, or `Contributor` plus `Role Based Access Control Administrator` / `User Access Administrator`.

## 3. Resource providers

Registration needs `*/register/action` (Contributor and Owner have it). Registration is per subscription and can take a few minutes ([resolve registration errors](https://learn.microsoft.com/azure/azure-resource-manager/troubleshooting/error-register-resource-provider)).

```bash
PROVIDERS="Microsoft.App Microsoft.CognitiveServices Microsoft.Search Microsoft.DocumentDB \
Microsoft.OperationalInsights Microsoft.Insights Microsoft.ContainerRegistry \
Microsoft.KeyVault Microsoft.Storage Microsoft.ManagedIdentity"

for ns in $PROVIDERS; do
  echo "Registering $ns"
  az provider register --namespace "$ns" --wait
done

for ns in $PROVIDERS; do
  printf "%-32s %s\n" "$ns" "$(az provider show -n "$ns" --query registrationState -o tsv)"
done
```

Pass: all 10 show `Registered`. (`az provider register` reference: [Learn](https://learn.microsoft.com/cli/azure/provider#az-provider-register).)

## 4. Region access checks

Doc 21 verified availability on 2026-09-29; these commands re-check it for **your** subscription (offer type and policy can hide SKUs).

### 4.1 `indonesiacentral` (app + data)

```bash
# Container Apps environment + workload profiles
az provider show -n Microsoft.App \
  --query "resourceTypes[?resourceType=='managedEnvironments'].locations[]" -o tsv | grep -i "indonesia central"
az containerapp env workload-profile list-supported -l "$LOC_APP" -o table

# Cosmos DB (zones, residency-restricted backups)
az cosmosdb locations show --location "Indonesia Central" -o jsonc

# Storage (ZRS), Key Vault, ACR, monitoring: resource type listed in region
for pair in "Microsoft.Storage storageAccounts" "Microsoft.KeyVault vaults" \
            "Microsoft.ContainerRegistry registries" "Microsoft.OperationalInsights workspaces" \
            "Microsoft.Insights components"; do
  set -- $pair
  printf "%-40s " "$1/$2"
  az provider show -n "$1" --query "resourceTypes[?resourceType=='$2'].locations[]" -o tsv \
    | grep -qi "indonesia central" && echo OK || echo MISSING
done
```

Pass: every line OK; `list-supported` shows `Consumption`; Cosmos output shows `supportsAvailabilityZone: true`. Cosmos serverless in this region is confirmed only by a price meter (doc 21), so treat it as **UNVERIFIED** until `azd provision` creates it (fallback: provisioned autoscale, doc 21 section 10).

Also confirm that Foundry is **not** expected here (this is why the AI tier sits in `eastus2`):

```bash
az cognitiveservices account list-skus --kind AIServices --location "$LOC_APP" -o table   # expect empty
```

### 4.2 `eastus2` (Foundry, models, Content Safety)

```bash
# AIServices S0 is offered
az cognitiveservices account list-skus --kind AIServices --location "$LOC_AI" -o table

# Required models from 00 (GPT-6 text/vision, KB model, embeddings, default image engine)
for m in gpt-6-luna gpt-6-sol gpt-5.6-luna text-embedding-3-large gpt-image-2; do
  az cognitiveservices model list -l "$LOC_AI" \
    --query "[?model.name=='$m'].{model:model.name, version:model.version, format:model.format, skus:join(',', model.skus[].name)}" -o table
done

# Optional models: selectable image engines
for m in gpt-image-2.5-flare gpt-image-2.5-sunburst FLUX.2-pro FLUX.1-Kontext-pro gpt-image-1-mini gpt-image-1.5; do
  az cognitiveservices model list -l "$LOC_AI" \
    --query "[?model.name=='$m'].{model:model.name, version:model.version, format:model.format, skus:join(',', model.skus[].name)}" -o table
done
```

Pass: each required model (`gpt-6-luna` 2026-09-22, `gpt-6-sol` 2026-09-22, `gpt-5.6-luna` 2026-07-09, `text-embedding-3-large` 1, `gpt-image-2` 2026-04-21) returns at least one row whose `skus` contains `GlobalStandard` (GPT-6 has no Regional Standard; Data Zone Standard US is the pilot option). Optional engines only matter if you plan to enable them (section 6 and [05](05-deployment-runbook.md)); an empty row sets the matching `JR_DEPLOY_*` flag to `false` and is not a blocker:

| Optional model | Deployment (00) | Flag | Expected in `eastus2` |
|---|---|---|---|
| `gpt-image-2.5-flare` | `image-flare` | `JR_DEPLOY_IMAGE_FLARE` | **UNVERIFIED** (absent from region tables; try on day 0) |
| `gpt-image-2.5-sunburst` | `image-sunburst` | `JR_DEPLOY_IMAGE_SUNBURST` | **UNVERIFIED** (same) |
| `FLUX.2-pro` | `image-flux` | `JR_DEPLOY_IMAGE_FLUX` | Yes (Global Standard); record the `format` value (expected `Black Forest Labs`, **UNVERIFIED**) |
| `FLUX.1-Kontext-pro` | `image-kontext` | `JR_DEPLOY_IMAGE_KONTEXT` | Yes; record `format` as above |
| `gpt-image-1-mini` | `image-mini` | `JR_DEPLOY_IMAGE_MINI` | Yes, ACCESS |
| `gpt-image-1.5` | `image-gpt15` | `JR_DEPLOY_IMAGE_GPT15` | Yes, ACCESS, retires 2026-12-16 |

Record the `version` and `format` values; Bicep needs them for the deployments `chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`, `image-gpt2` and every enabled optional engine ([03](03-infrastructure-as-code.md)). Model details: [22-model-selection](../research/technical/22-model-selection.md). Command reference: [az cognitiveservices model list](https://learn.microsoft.com/cli/azure/cognitiveservices/model), [deploy models with CLI](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/create-model-deployments).

### 4.3 `eastus` (Vision)

```bash
az cognitiveservices account list-skus --kind AIServices --location "$LOC_VISION" -o table
```

Optional image engine `image-mai` (`MAI-Image-2.6-Flash` on `ai-jr-eus-*`, **PREVIEW**, not offered in East US 2, per 00):

```bash
az cognitiveservices model list -l "$LOC_VISION" \
  --query "[?contains(model.name,'MAI-Image')].{model:model.name, version:model.version, format:model.format, skus:join(',', model.skus[].name)}" -o table
```

Pass: `S0` listed; `MAI-Image-2.6-Flash` (version 2026-07-31) with `GlobalStandard` and `format` `Microsoft` (only needed if `JR_DEPLOY_IMAGE_MAI=true`; do not pick the `MAI-Image-2.5*` family, it retires 2026-10-01). Multimodal embeddings 4.0 and Read 4.0 regional support cannot be checked from the CLI; it comes from the [Image Analysis region table](https://learn.microsoft.com/azure/ai-services/computer-vision/overview-image-analysis#region-availability) and is proven by the postprovision smoke test. Image Analysis 4.0 retires 2028-09-25 (doc 18).

### 4.4 `swedencentral` (AI Search + Foundry IQ)

```bash
az provider show -n Microsoft.Search \
  --query "resourceTypes[?resourceType=='searchServices'].locations[]" -o tsv | grep -i "sweden central"

# Service count quota per tier in the region (Basic: up to 16 per subscription per region)
az search usage list -l "$LOC_SEARCH" -o table

# Name check once the token is known (after `azd provision --preview` or from azd env values)
az search service check-name-availability --name "srch-jr-$AZURE_ENV_NAME-<token>" --type searchServices
```

Pass: region listed, Basic usage below limit, name available. References: [az search usage list](https://learn.microsoft.com/cli/azure/search/usage), [check-name-availability](https://learn.microsoft.com/cli/azure/search/service#az-search-service-check-name-availability), [Search service limits](https://learn.microsoft.com/azure/search/search-limits-quotas-capacity).

Caveat: "high demand, prevents creation of new search services" is a capacity state, not visible through these commands ([Search regions](https://learn.microsoft.com/azure/search/search-region-support)). Sweden Central is not flagged today, but the only real proof is creating the service. Run `azd provision` on day 0. If creation fails there is no in-policy fallback region (doc 21 section 10); escalate to the user for Southeast Asia or Central US approval.

### 4.5 Soft-deleted names (after any earlier `azd down`)

Key Vault and Cognitive Services accounts are soft-deleted and block name reuse until purged:

```bash
az keyvault list-deleted --query "[?contains(name,'kv-jr-')].name" -o tsv
az cognitiveservices account list-deleted --query "[?contains(name,'ai-jr-')].name" -o tsv
```

Pass: empty, or purge with `azd down --purge` ([09](09-cost-and-teardown.md)) / `az cognitiveservices account purge`. Deleted AI accounts also hold their model quota until purged (up to 48 h) ([quota: resource deletion](https://learn.microsoft.com/azure/foundry/openai/how-to/quota#resource-deletion)). `pilot` Key Vault has purge protection on (00), so its name cannot be reused for the retention period.

## 5. Model quota

### 5.1 How quota works

- Quota is per subscription, per region, per model, per deployment type; each deployment is assigned part of it. For token models, 1 capacity unit = 1,000 TPM ([quota](https://learn.microsoft.com/azure/foundry/openai/how-to/quota)).
- Foundry now uses **quota tiers** (Free, Tier 1 to 6) that auto-upgrade with usage; EA / MCA-E customers start higher ([quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits#quota-tiers)).
- Subscription-level quota pooling (Global Standard shared across regions) started after 2026-05-07 for some models, "soon all models". Whether it already applies to our models is **UNVERIFIED**; read the Usages API output instead of assuming.
- GPT-6 (`gpt-6-sol`, `gpt-6-luna`) has the same per-model tier allocations; "some quota tiers require quota requests for the GPT-6 family", but Learn does not attach that caveat to Sol or Luna. Treat both as deployable on day 0 ([22 section 1.4](../research/technical/22-model-selection.md#14-default-quota-global-standard--data-zone-standard-per-model-per-subscription-and-region)). No other GPT-6 model is deployed (00: ceiling is `gpt-6-sol` at `high`).
- Reasoning tokens count as output tokens and consume TPM. With `chat` at `xhigh` and Sol at `high` (00), budget about 3K reasoning tokens per call (**UNVERIFIED**) when sizing capacity.

### 5.2 Default limits for our deployments (Tier 1, Global Standard)

| Deployment (00) | Model | Tier 1 default | Source |
|---|---|---|---|
| `image-gpt2` (default image engine) | `gpt-image-2` | **5 to 9 req/min** (00): 5 images/min per deployment (image how-to), 6 RPM (Tier 1 table), 9 RPM (quick reference). Plan for **5**. | [image how-to](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#quotas-and-limits), [quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits) |
| `chat` | `gpt-6-luna` | 1,000,000 TPM / 1,000 RPM | [Tier 1 table](https://learn.microsoft.com/azure/foundry/openai/quotas-limits#quota-tiers) |
| `vision-judge`, `chat-fallback` | `gpt-6-sol` (one quota line shared by both deployments) | 1,000,000 TPM / 1,000 RPM | Tier 1 table |
| `kb-model` | `gpt-5.6-luna` | Tier 1 table (**UNVERIFIED** exact value; read section 5.3) | Tier 1 table |
| `embed` | `text-embedding-3-large` | 1,000,000 TPM | Tier 1 table |
| `image-flare`, `image-sunburst` (optional) | `gpt-image-2.5-flare` / `-sunburst` | **5 RPM at every tier** | [quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits) |
| `image-flux` (optional) | `FLUX.2-pro` | 15 RPM (low tier), then 30, 100 | [FLUX how-to](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-flux) |
| `image-kontext` (optional) | `FLUX.1-Kontext-pro` | 6 RPM | FLUX how-to |
| `image-mini` (optional) | `gpt-image-1-mini` | 12 RPM (Tier 1); limited access | [quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits) |
| `image-gpt15` (optional) | `gpt-image-1.5` | 9 RPM (Tier 1 table and quick reference); requires limited access approval | [quotas and limits](https://learn.microsoft.com/azure/foundry/openai/quotas-limits) |
| `image-mai` (optional, `ai-jr-eus-*`) | `MAI-Image-2.6-Flash` | 6 RPM (Tier 1), 24 (Tier 4); **PREVIEW** | [MAI image how-to](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-mai-image) |

Token quota is ample for the hackathon. **Image quota is the bottleneck** (doc 18, R02): one campaign with 3 Guardian loops can use 3 to 9 images, so 5 images/min stalls parallel runs and golden-set evals.

Suggested starting capacity (00 proposals, kept in `main.parameters.json`, see [03](03-infrastructure-as-code.md)): `chat` 200 (200K TPM), `vision-judge` 150, `chat-fallback` 100 (together 250K TPM on the `gpt-6-sol` line), `kb-model` 50, `embed` unchanged, `image-gpt2` all available image capacity (`JR_IMAGE_GPT2_CAPACITY`), each other enabled image engine at its default (5 req/min or 1 unit).

### 5.3 Check quota and capacity

```bash
# Current usage vs limit in each AI region (quota names look like OpenAI.GlobalStandard.<model>)
az cognitiveservices usage list -l "$LOC_AI" \
  --query "[?contains(name.value,'gpt-6-') || contains(name.value,'gpt-5.6-luna') || contains(name.value,'gpt-image-') || contains(name.value,'FLUX') || contains(name.value,'text-embedding-3-large')].{quota:name.value, used:currentValue, limit:limit}" \
  -o table

# MAI quota in the Vision region (only if image-mai will be enabled)
az cognitiveservices usage list -l "$LOC_VISION" \
  --query "[?contains(name.value,'MAI-Image')].{quota:name.value, used:currentValue, limit:limit}" -o table

# Deployable capacity per region and deployment type for one model (fill version from section 4.2).
# Repeat for gpt-6-luna, gpt-6-sol, gpt-5.6-luna and every image engine you plan to enable.
# modelFormat: OpenAI for gpt-*; FLUX uses the format recorded in 4.2 (UNVERIFIED); MAI uses Microsoft (query LOC_VISION)
MODEL=gpt-image-2; VERSION="<version>"
az rest --method get \
  --url "https://management.azure.com/subscriptions/$AZURE_SUBSCRIPTION_ID/providers/Microsoft.CognitiveServices/modelCapacities?api-version=2024-10-01&modelFormat=OpenAI&modelName=$MODEL&modelVersion=$VERSION" \
  --query "value[?location=='$LOC_AI'].{location:location, sku:properties.skuName, available:properties.availableCapacity}" -o table

# Your quota tier (PREVIEW API version)
az rest --method get \
  --url "https://management.azure.com/subscriptions/$AZURE_SUBSCRIPTION_ID/providers/Microsoft.CognitiveServices/quotaTiers?api-version=2025-10-01-preview" \
  --query "value[].properties" -o jsonc
```

Pass: every required model shows `limit - used` at least the planned capacity; `gpt-image-2` shows `GlobalStandard` available capacity in `eastus2`; every optional engine you plan to enable shows capacity above 0 (the preprovision hook refuses to enable an engine with 0 capacity, [03](03-infrastructure-as-code.md)). The quota tier output decides the `gpt-image-2` RPM (Tier 1 = 6). REST references: [Usages](https://learn.microsoft.com/rest/api/aiservices/accountmanagement/usages/list), [Model Capacities](https://learn.microsoft.com/rest/api/aiservices/accountmanagement/model-capacities/list).

### 5.4 Request an increase

1. Foundry portal > **Operate / Quota** (`https://ai.azure.com/resource/quota`), select the `gpt-image-2` Global Standard line for `eastus2` (and, if enabled, `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash` in `eastus`), **Request quota**; or submit the form directly: <https://aka.ms/oai/stuquotarequest>.
2. Ask for a concrete number with a reason, for example "gpt-image-2, GlobalStandard, eastus2, 30 images/min, hackathon demo plus eval runs on <dates>".
3. Record the ticket id in the pre-flight checklist.
4. After approval, allow up to **15 minutes** for propagation, then re-run section 5.3.

Lead time: Microsoft publishes no SLA. Requests are processed in order received and favor subscriptions that actively use their current quota; others may be denied ([quota](https://learn.microsoft.com/azure/foundry/openai/how-to/quota#request-more-quota)). Plan for **several business days (UNVERIFIED)**: submit on day 0 and use the S1 deployment to show real usage.

While waiting (doc 18, S10): client-side semaphore (max 2 in flight), `medium` quality inside loops, and a cached demo run. A second `gpt-image-2` deployment helps only if the per-deployment limit, not the subscription quota line, is what throttles you (**UNVERIFIED**: deployments of one model in one region draw from the same quota). Fallbacks per 00: the image engine is selectable, so spread load across other enabled engines (each model has its own quota line): with `IMAGE_AUTO_FALLBACK=true` the api switches to the next engine in `IMAGE_MODEL_FALLBACK_ORDER` (for example `image-flare`, `image-flux`, then `image-mai` if preview is allowed); `image-gpt15` and `image-mini` only if limited access was approved. A tier 3 image account in `swedencentral` (doc 21 section 10) is not in 00 and needs a 00 update first.

## 6. Foundry and Azure OpenAI access

| Item | Requirement | Status |
|---|---|---|
| `gpt-image-2` | Listed as **Generally Available**; no access form | [image how-to](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e) |
| `gpt-image-2.5-flare`, `gpt-image-2.5-sunburst` (optional `image-flare`, `image-sunburst`) | GA, no access form; eastus2 availability **UNVERIFIED** | Try on day 0 (section 4.2) |
| `gpt-image-1.5` (optional `image-gpt15` in 00) | **Limited access preview** (ACCESS); apply at <https://aka.ms/oai/gptimage1.5access> on day 0 if you want this engine; allow about 10 business days (**UNVERIFIED** for this form); retires 2026-12-16 | Keep `JR_DEPLOY_IMAGE_GPT15=false` until approved |
| `gpt-image-1-mini` (optional `image-mini` in 00) | GA in the retirement schedule but **limited access** in the image how-to (ACCESS); apply with the same limited access process (**UNVERIFIED** form) | Keep `JR_DEPLOY_IMAGE_MINI=false` until deployable; would be the UMKM "Hemat" engine |
| `gpt-image-1` | Limited access preview; retires 2026-10-23 | Not used |
| `FLUX.2-pro`, `FLUX.1-Kontext-pro` (optional `image-flux`, `image-kontext`) | GA, no access form found; **no built-in content filter** ("Foundry doesn't provide built-in content filtering for FLUX models at deployment time") | Content Safety image analysis on every output is mandatory (doc 13, [05](05-deployment-runbook.md)) |
| `MAI-Image-2.6-Flash` on `ai-jr-eus-*` (optional `image-mai` in 00) | **PREVIEW**; no access form found in Learn (**UNVERIFIED**); East US only among our regions | Confirm with section 4.3 query; shown only when `IMAGE_ALLOW_PREVIEW_MODELS=true` |
| `gpt-6-luna`, `gpt-6-sol`, `gpt-5.6-luna`, text-embedding-3-large | Available by default with quota; no registration | Tier 1 table |
| Foundry IQ knowledge base model | GPT-6 is **not** a supported KB model (list ends at `gpt-5.6-*`) | `kb-brand` uses `kb-model` (`gpt-5.6-luna`) ([create a knowledge base](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base)) |
| Modified guardrails or abuse monitoring | Separate registration forms ([limited access](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/limited-access)); allow about 10 business days for Limited Access processing ([FAQ](https://learn.microsoft.com/azure/ai-services/cognitive-services-limited-access)) | Not needed; `jr-guardrail` keeps defaults or stricter |
| Photoreal minors in image generation | Blocked by default | Keep blocked (doc 13) |
| Subscription offer type | Some offer types (free trial, certain sponsorship or credit-only offers) may not get Foundry model quota | **UNVERIFIED**, ask organizers |
| First AIServices account in a subscription | May require accepting Responsible AI terms once in the portal before ARM/Bicep creation succeeds | **UNVERIFIED**; if `azd provision` fails with a terms error, create one AIServices resource in the portal, then delete it |

## 7. Subscription policy checks

### 7.1 Allowed locations

The built-in policies **Allowed locations** (`e56962a6-4747-49cd-b67b-bf8b01975c4c`) and **Allowed locations for resource groups** (`e765b5de-1225-4ba3-bd56-1ac6695af988`) must allow all 4 regions (and `indonesiacentral` for the resource group) ([built-in policies](https://learn.microsoft.com/azure/governance/policy/samples/built-in-policies#general)).

```bash
az policy assignment list --disable-scope-strict-match \
  --query "[?contains(policyDefinitionId,'e56962a6-4747-49cd-b67b-bf8b01975c4c') || contains(policyDefinitionId,'e765b5de-1225-4ba3-bd56-1ac6695af988')].{name:displayName, scope:scope, enforcement:enforcementMode, params:parameters}" \
  -o jsonc

# Any other assignment (initiatives can embed location, SKU, tag or network rules)
az policy assignment list --disable-scope-strict-match \
  --query "[].{name:displayName, definition:policyDefinitionId, enforcement:enforcementMode}" -o table
```

Pass: no allowed-locations assignment, or its `listOfAllowedLocations` contains `indonesiacentral`, `eastus2`, `eastus`, `swedencentral`. Also look for policies that deny: role assignments, public network access on Storage / Search / Cognitive Services, local auth settings, specific SKUs (Basic Search, S0 AIServices), or required tags other than the 00 set. `global`-location resources are excluded from Allowed locations.

### 7.2 Questions for an event-provided subscription

| # | Question | Why it matters |
|---|---|---|
| 1 | Are `indonesiacentral`, `eastus2`, `eastus`, `swedencentral` all allowed? | Topology needs all 4 (doc 21 open Q2) |
| 2 | Do we get Owner, or Contributor + RBAC Administrator, at subscription scope? | Bicep creates the resource group and role assignments |
| 3 | Can we request quota increases on this subscription, and who submits them? | `gpt-image-2` 5 images/min default |
| 4 | Offer type and spending cap or credit amount? When does it expire? | Budget alerts, Foundry eligibility, teardown date |
| 5 | Can we create Entra app registrations (for GitHub OIDC)? | `azd pipeline config` |
| 6 | Any policies on public endpoints, local auth, tags, SKUs? | Search, Storage and ACA ingress are public with RBAC for the hackathon |
| 7 | Is a Foundry resource or project pre-created for us, and must we use it? | Would override 00 names and regions |
| 8 | May we keep resources after the event, or is the subscription wiped? | `pilot` continuity |

Fallback if answers block us: a personal or team subscription (doc 18, R04), same 00 conventions.

## 8. Pre-flight checklist

| # | Check | Owner | Pass criteria | Ref |
|---|---|---|---|---|
| 1 | Tools installed | Builder | `az` >= 2.51.0, `azd` latest (>= 1.22.1), `az bicep version` latest, Docker running with amd64 builds, Node 22, Python 3.12 + `uv`, `gh` authenticated | Section 1 |
| 2 | Logged in to the right subscription | Builder | `az account show --query id -o tsv` equals `$AZURE_SUBSCRIPTION_ID`; `azd auth login --check-status` succeeds | Top |
| 3 | Role assignment rights | Subscription admin | Owner, or Contributor + RBAC Administrator / User Access Administrator at subscription scope | Section 2 |
| 4 | Quota read rights | Subscription admin | `az cognitiveservices usage list -l eastus2` returns rows (not 403) | Section 2, 5.3 |
| 5 | 10 resource providers registered | Builder | All `Registered` | Section 3 |
| 6 | App tier region | Builder | ACA, Storage, Cosmos, Key Vault, ACR, Log Analytics, App Insights all OK in `indonesiacentral` | 4.1 |
| 7 | AI region | Builder | AIServices S0 in `eastus2`; required models (`gpt-6-luna`, `gpt-6-sol`, `gpt-5.6-luna`, `text-embedding-3-large`, `gpt-image-2`) with `GlobalStandard`; optional image engines checked and `JR_DEPLOY_IMAGE_*` flags decided; versions and formats recorded | 4.2, 4.3 |
| 8 | Vision region | Builder | AIServices S0 in `eastus` | 4.3 |
| 9 | Search region | Builder | `searchServices` in `swedencentral`; Basic usage below 16 | 4.4 |
| 10 | No blocking soft-deleted names | Builder | `list-deleted` empty or purged | 4.5 |
| 11 | Token quota | Builder | `limit - used` covers planned capacity for `chat` (`gpt-6-luna`), `vision-judge` + `chat-fallback` (`gpt-6-sol`), `kb-model` (`gpt-5.6-luna`), `embed`; quota tier recorded | 5.3 |
| 12 | Image quota | Builder | `gpt-image-2` GlobalStandard capacity available in `eastus2`; capacity above 0 for every image engine to be enabled (MAI in `eastus`); increase request submitted, ticket id recorded | 5.3, 5.4 |
| 13 | Model access | Builder | `gpt-image-2` deployable without a form (confirmed by the S1 deployment); `gpt-image-1.5` / `gpt-image-1-mini` access applications submitted or `JR_DEPLOY_IMAGE_GPT15` / `JR_DEPLOY_IMAGE_MINI` left `false`; MAI preview opt-in decided | Section 6 |
| 14 | Allowed locations | Subscription admin / organizer | All 4 regions allowed; RG location `indonesiacentral` allowed | 7.1 |
| 15 | Other deny policies | Subscription admin / organizer | None block role assignments, public endpoints, Basic Search, S0 AIServices or the 00 tag set | 7.1 |
| 16 | Event subscription answers | Organizer | Questions 1 to 8 answered in writing | 7.2 |
| 17 | Entra app registration allowed | Tenant admin | `azd pipeline config` can create the OIDC app (or a pre-made one is provided) | Section 2 |
| 18 | Budget alert | Subscription admin | Budget on `RG-RnD-JagaRupa` (dev/demo USD 30/day threshold) created right after provision | [09](09-cost-and-teardown.md) |
| 19 | Day-0 provision | Builder | `azd provision` for `dev` succeeds, including `srch-jr-dev-*` in `swedencentral` and the `image-gpt2` deployment | [05](05-deployment-runbook.md), [07](07-verification-and-smoke-tests.md) |

When rows 1 to 17 pass, continue with [03-infrastructure-as-code](03-infrastructure-as-code.md), then [05-deployment-runbook](05-deployment-runbook.md). Failures during these checks: [10-troubleshooting](10-troubleshooting.md).

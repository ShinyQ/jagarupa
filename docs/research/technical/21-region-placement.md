# 21. Region placement per service (Indonesia Central first)

> Scope: apply the user's per-service region priority to every Azure service JagaRupa needs, verify availability in `indonesiacentral`, `eastus`, `eastus2` and `swedencentral`, and define the resulting topology, cross-region data flows, data residency, Bicep parameters and fallbacks. "JagaRupa" is the working name (see [06-naming](../business/06-naming.md)). Researched 2026-09-29 against Microsoft Learn plus read-only Azure Resource Manager (ARM) provider metadata and the Azure Retail Prices API queried the same day. **This doc supersedes the "Sweden Central for everything" verdict in [18 section 1](18-risks-and-spikes.md#1-region-verdict-sweden-central-verified) and [17 section 6](17-platform-and-deploy.md#6-region-selection).** Tags: **PREVIEW**, **REGION-LIMITED**, **UNVERIFIED** as in the rest of the set.

> **Update 2026-09-29 (model selection):** the user switched every chat, reasoning and vision role to the **GPT-6 family** (`chat` = `gpt-6-luna` at reasoning effort `xhigh` on every call, `vision-judge` and `chat-fallback` = `gpt-6-sol` at `high` as the ceiling; `gpt-6-astra` excluded by user decision, no `judge-premium`) with one exception, `kb-model` = `gpt-5.6-luna` (Foundry IQ does not support GPT-6 as a KB model), and made the **image engine user-selectable** (default `gpt-image-2`; options `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash` **PREVIEW**; enterprise `gpt-image-2.5-sunburst`). GPT-6 is available in `eastus2` as Global Standard and Data Zone Standard US (also `eastus` and `swedencentral` Global Standard), so **no placement change is needed**: models stay in `ai-eus2`, only `image-mai` lives in `ai-eus`. The model rows below are updated; `gpt-5-mini`, `gpt-5.4`, `gpt-5.4-mini` and `gpt-4.1` rows are kept as historical evidence only. Details: [22-model-selection](22-model-selection.md).

> **Update 2026-09-30 (as built, feature 002):** AI Search moved from `swedencentral` to **`southeastasia`** (tier 3, user approved) because Basic creation in Sweden Central failed with `ResourcesForSkuUnavailable`. Southeast Asia supports semantic ranker, agentic retrieval and AI enrichment; the cross-region KB model connection to `eastus2` is still spike S4. Sweden Central references below are historical.

## TL;DR

- **Indonesia Central cannot host any Foundry or Azure AI (Cognitive Services) resource.** `Microsoft.CognitiveServices/accounts` does not list Indonesia Central as a location, `list-skus` returns nothing there for `AIServices` or `ComputerVision`, Indonesia Central is not in the Foundry project region list, and it appears in **no** table of the model region page. So a Foundry resource in Indonesia Central cannot deploy **any** model, Global Standard included. Global Standard changes where inference is processed, not where the resource can live.
- **Indonesia Central hosts the whole app and data tier (tier 1):** Container Apps (Consumption + D/E workload profiles), Blob Storage (UMKM photos and all generated assets), Cosmos DB NoSQL serverless, Key Vault, Log Analytics + Application Insights, Container Registry.
- **East US 2 hosts the primary Foundry resource (tier 2):** Foundry project, Agent Service prompt agent, `gpt-image-2` and the other selectable image engines (except MAI), GPT-6 chat and vision (`gpt-6-luna`, `gpt-6-sol`), the `gpt-5.6-luna` KB model, `text-embedding-3-large`, Content Safety and Foundry guardrails (incl. groundedness, **PREVIEW**), evaluations and the cloud AI Red Teaming agent (**PREVIEW**, East US 2 is the only candidate region that has it). East US 2 beats East US because East US has **no** `gpt-image-*` models.
- **East US hosts a second, small AI resource (tier 2):** Azure Vision multimodal embeddings 4.0 and Read OCR 4.0 (East US 2 is not in the Image Analysis region list), plus the optional `MAI-Image-2.6-Flash` image engine (**PREVIEW**, East US only, not East US 2).
- **Sweden Central hosts only Azure AI Search (tier 3):** Indonesia Central Search has no semantic ranker, no agentic retrieval (Foundry IQ) and no AI enrichment; East US and East US 2 are both footnoted "high demand, prevents the creation of new search services".
- **Count: 2 Foundry/AI accounts (East US 2 primary with the project, East US secondary without a project) + 1 Search service (Sweden Central). 4 regions in total, 1 of them (Indonesia Central) for everything that stores customer data except the Search index.**
- **What leaves Indonesia:** model inputs and outputs (photos, prompts, generated images, copy) for processing in the US / globally, image pixels to East US for embeddings and OCR, and **derived** asset metadata, text and vectors at rest in the Sweden Central Search index. Originals, finals, brand kits, jobs and logs stay in Indonesia Central.

## 1. Rule

User requirement (2026-09-29), applied **per service, not all-or-nothing**:

| Tier | Region(s) | When |
|---|---|---|
| 1 | **Indonesia Central** (`indonesiacentral`, Jakarta, 3 availability zones, no paired region) | Default for every service; data close to Indonesian users |
| 2 | **East US** (`eastus`) or **East US 2** (`eastus2`) | The service, feature, SKU or model the product needs is missing in tier 1 |
| 3 | **Sweden Central** (`swedencentral`) | Missing in both tier 2 regions |

Interpretation used in this doc:

- A service "is available" only if **every feature JagaRupa relies on** is available (for example, AI Search is present in Indonesia Central but lacks semantic ranker and agentic retrieval, so Search drops to a lower tier).
- Between East US and East US 2, pick the one that covers the most dependencies of that service **and** keeps tightly coupled services together (models, guardrails, Content Safety, evaluations, red teaming).
- Regions outside the list (for example Southeast Asia, 17 ms from Indonesia Central) are **not** used; they are raised as open questions where they would clearly help.

## 2. Verified availability matrix

Legend: **Y** available, **N** not available, **Blocked** exists but new creation blocked, **U** unverified. Model rows refer to the deployment type named in the row.

### 2.1 Foundry, models, safety, evaluation

| Capability | indonesiacentral | eastus | eastus2 | swedencentral | Evidence |
|---|---|---|---|---|---|
| Foundry resource (`Microsoft.CognitiveServices/accounts`, kind `AIServices`) | **N** | Y | Y | Y | ARM provider metadata (`az provider show -n Microsoft.CognitiveServices`), `az cognitiveservices account list-skus --location indonesiacentral` returns no SKUs; [Foundry project regions](https://learn.microsoft.com/azure/foundry/reference/region-support#foundry-projects) (Indonesia Central absent) |
| Foundry Agent Service (prompt agents, Responses API) | **N** | Y | Y | Y | [Agent Service regions](https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions#supported-regions) |
| Agent tools: Azure AI Search, MCP, function, file search | **N** | Y | Y | Y | [Tool support by region](https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions#tool-support-by-region-and-model) |
| `gpt-6-luna`, `gpt-6-sol` Global Standard (selected 2026-09-29, [22](22-model-selection.md); `gpt-6-astra` also listed but excluded by user decision) | **N** | Y | **Y** | Y | [Model regions, Global Standard](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#global-standard) |
| `gpt-6-luna`, `gpt-6-sol` Data Zone Standard | **N** | Y / Y (US) | **Y / Y (US)** | Y / Y (EU) | [Data Zone Standard](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#data-zone-standard) |
| GPT-6 Regional Standard | **N** | N | N | N | [Standard/Regional](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#standardregional) |
| `gpt-5.6-luna` (KB model, Foundry IQ does not support GPT-6) Global Standard | **N** | U | Y | U | [22](22-model-selection.md) section 5.1; `eastus` and `swedencentral` not re-checked (**UNVERIFIED**) |
| (historical) `gpt-5-mini`, `gpt-5.4`, `gpt-5.4-mini`, `gpt-4.1` Global Standard | **N** | Y | Y | Y | [Model regions, Global Standard](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#global-standard) |
| Same models, Data Zone Standard (US / EU) | **N** | Y | Y | Y | [Data Zone Standard](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#data-zone-standard) |
| `gpt-4.1` Regional Standard | **N** | Y | Y | Y | [Standard/Regional](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability#standardregional) (GPT-5.x not listed as Regional Standard) |
| `gpt-image-2` Global Standard (no Data Zone, no Regional) | **N** | **N** | Y | Y | Model regions, Global Standard, Americas and Europe tables |
| `gpt-image-1.5` Global Standard / Data Zone Standard | **N** | N / N | Y / Y | Y / Y | Same page |
| `gpt-image-2.5-flare` / `-sunburst` (selectable engines) | **N** | U | U | U | Not in any region table ([10](10-foundry-image-models.md), [22](22-model-selection.md)); Global meters and quota rows exist; fixed **5 RPM** at every tier; **UNVERIFIED**, test in portal |
| MAI-Image-2.5 / 2.5-Flash / 2.5-Pro / 2.6 / 2.6-Flash (Global Standard; `MAI-Image-2.6-Flash` is the opt-in **PREVIEW** engine, 2.5 family retires 2026-10-01) | **N** | Y | **N** | Y | Model regions, "other Foundry Models sold by Azure", Global Standard |
| FLUX.1-Kontext-pro, FLUX.2-pro (Global Standard; `FLUX.2-pro` is a selectable engine, no built-in content filter) | **N** | Y | Y | Y | Same table |
| `text-embedding-3-large` Global / Data Zone / Regional Standard | **N** | Y / Y / Y | Y / Y / Y | Y / Y / Y | Model regions |
| Cohere Embed v3 Multilingual (serverless API) | **N** | Y | Y | Y | [Serverless availability](https://learn.microsoft.com/azure/machine-learning/concept-endpoint-serverless-availability) |
| Cohere `embed-v-4-0` (sold by Azure) | **N** | U | U | U | Absent from every region table; **UNVERIFIED** (same as [18](18-risks-and-spikes.md)) |
| Azure Vision multimodal embeddings 4.0 | **N** | Y | **N** | Y | [Image Analysis regions](https://learn.microsoft.com/azure/ai-services/computer-vision/overview-image-analysis#region-availability) |
| Azure Vision Image Analysis 4.0 Read (OCR) | **N** | Y | **N** | Y | Same table ("Analyze Image"); Image Analysis 4.0 **retires 2028-09-25** ([18](18-risks-and-spikes.md)) |
| Content Safety / guardrails: content harms (text + image), Prompt Shields, protected material, blocklists, PII, content provenance | **N** | Y | Y | Y | [Content Safety regions](https://learn.microsoft.com/azure/ai-services/content-safety/region-availability) |
| Groundedness detection (**PREVIEW**) | **N** | Y | Y | Y | Same page |
| Task adherence (**PREVIEW**) | **N** | Y (global routing) | Y (global routing) | Y (global routing) | Same page: "not available for in-region, global routing is used" |
| Foundry batch evaluations | **N** | Y | Y | Y | [Evaluation regions](https://learn.microsoft.com/azure/foundry/concepts/evaluation-regions-limits-virtual-network) |
| Risk and safety evaluators | **N** | Y | Y | Y | Same page |
| Groundedness Pro evaluator | **N** | N | Y | Y | Same page |
| Protected material evaluator | **N** | N | Y | N | Same page |
| Cloud AI Red Teaming agent (**PREVIEW**) | **N** | N | Y | N | Same page (East US 2, North Central US only) |
| Agent playground evaluations | **N** | Y | Y | Y | Same page |

### 2.2 Search

| Capability | indonesiacentral | eastus | eastus2 | swedencentral | Evidence |
|---|---|---|---|---|---|
| Azure AI Search service (create new) | Y | **Blocked** (footnote 2) | **Blocked** (footnote 2) | Y | [Search regions](https://learn.microsoft.com/azure/search/search-region-support): "This region is in high demand, which prevents the creation of new search services" |
| Basic tier | U (portal hides unavailable tiers) | Blocked | Blocked | Y | Same page, capacity note |
| Semantic ranker | **N** | Y | Y | Y (also free tier) | Same page |
| Agentic retrieval (Foundry IQ knowledge bases) | **N** | Y | Y | Y (also free tier) | Same page; [agentic retrieval](https://learn.microsoft.com/azure/search/agentic-retrieval-overview) |
| AI enrichment (built-in skills) | **N** | Y | Y | Y | Same page |
| Query rewrite | **N** | Y | Y | Y | Same page |
| Integrated vectorization with Azure OpenAI embedding skill / vectorizer | Y (no same-region requirement) | Y | Y | Y | [Generate embeddings](https://learn.microsoft.com/azure/search/vector-search-how-to-generate-embeddings#create-resources-in-the-same-region), [vectorizer best practices](https://learn.microsoft.com/azure/search/vector-search-how-to-configure-vectorizer#best-practices) |
| Vision multimodal embeddings skill + vectorizer (**PREVIEW**) | N (no Vision) | Y | N | Y | [Skill regions](https://learn.microsoft.com/azure/search/cognitive-search-skill-vision-vectorize#supported-regions) |
| Availability zones | Y | Y | Y | Y | Search regions |

### 2.3 App and data platform

| Capability | indonesiacentral | eastus | eastus2 | swedencentral | Evidence |
|---|---|---|---|---|---|
| Container Apps (apps + jobs) | Y | Y | Y | Y | ARM `Microsoft.App/containerApps`, `jobs` locations |
| Container Apps workload profiles (Consumption, Flex, D4 to D32, E4 to E32) | Y | Y | Y | Y | `az containerapp env workload-profile list-supported -l indonesiacentral`; [workload profiles](https://learn.microsoft.com/azure/container-apps/workload-profiles-overview) ("All supported regions" for Consumption, D, E) |
| Serverless GPU profiles | U | U | U | Y | Same page (not needed) |
| Cosmos DB for NoSQL | Y | Y | Y | Y | ARM `Microsoft.DocumentDB/databaseAccounts` |
| Cosmos DB serverless | Y (price meter exists) | Y | Y | Y | Retail Prices API meter "Azure Cosmos DB serverless, 1M RUs" in `indonesiacentral`; [serverless](https://learn.microsoft.com/azure/cosmos-db/serverless) (single region only); confirm at creation |
| Cosmos DB availability zones, residency-restricted backups | Y (`supportsAvailabilityZone: true`, `isResidencyRestricted: true`, backup redundancy Local / Zone) | Y | Y | Y | `az cosmosdb locations show --location "Indonesia Central"` |
| Blob Storage (Hot, LRS / ZRS) | Y | Y | Y | Y | ARM `Microsoft.Storage/storageAccounts`; [regions list](https://learn.microsoft.com/azure/reliability/regions-list) (3 zones, no paired region, so plan ZRS; GRS behavior **UNVERIFIED**) |
| Key Vault | Y | Y | Y | Y | ARM `Microsoft.KeyVault/vaults` |
| Log Analytics workspace, Application Insights | Y | Y | Y | Y | ARM `Microsoft.OperationalInsights/workspaces`, `Microsoft.Insights/components` |
| Container Registry | Y | Y | Y | Y | ARM `Microsoft.ContainerRegistry/registries` |
| Azure Machine Learning workspace (hub-based projects) | **N** | Y | Y | Y | ARM `Microsoft.MachineLearningServices/workspaces` (not needed; Foundry projects are used) |

## 3. Placement

| Service | Chosen region | Tier | Reason | Evidence |
|---|---|---|---|---|
| Container Apps environment (`web`, `api` incl. rembg segmenter, `mcp`), Consumption; D4 profile if premium ingress is needed | **Indonesia Central** | 1 | Available with workload profiles; users and uploads stay local | ARM, `list-supported` |
| Container Registry (Basic) | **Indonesia Central** | 1 | Same region as ACA pulls | ARM |
| Blob Storage: `raw/`, `library/`, `cutouts/`, `composed/`, `brandbook/` (UMKM photos and all outputs) | **Indonesia Central** (ZRS) | 1 | Originals and finals at rest in Indonesia | ARM, regions list |
| Cosmos DB NoSQL serverless (tenants, brands, rules_packs, jobs/events, assets, usage_ledger) | **Indonesia Central** | 1 | Available, residency-restricted backups | ARM, Retail Prices, `cosmosdb locations` |
| Key Vault | **Indonesia Central** | 1 | Available | ARM |
| Log Analytics + Application Insights (OTel traces from `api`, Foundry tracing target) | **Indonesia Central** | 1 | Available; traces can contain prompts, so keep local. Foundry project to App Insights cross-region link is **UNVERIFIED** (check in spike S4, extended) | ARM |
| Foundry resource `ai-eus2` (kind `AIServices`) + Foundry project | **East US 2** | 2 | Not creatable in Indonesia Central; East US 2 has every model and safety feature plus red teaming | ARM, Foundry region list |
| Agent Service: "Ask the brand book" prompt agent | **East US 2** | 2 | Must live in the Foundry project | Agent Service regions |
| Chat + vision: `chat` = `gpt-6-luna` (Brief, Copywriter, Brand Kit, first-pass Guardian/Slop), `vision-judge` = `gpt-6-sol` (final Guardian verdict, eval judge), `chat-fallback` = `gpt-6-sol`; effort Luna `xhigh`, Sol `high` (ceiling, never `max`); `gpt-6-astra` excluded by user decision; `kb-model` = `gpt-5.6-luna` | **East US 2**, Global Standard (switch to Data Zone Standard US for a pilot) | 2 | Resource region decides; all GPT-6 models in eastus2 for Global and Data Zone US (no Regional Standard) | Model regions, [22](22-model-selection.md) |
| Selectable image engines: `gpt-image-2` (default), `gpt-image-2.5-flare`, `FLUX.2-pro`, enterprise `gpt-image-2.5-sunburst`; optional `gpt-image-1.5`, `gpt-image-1-mini`, FLUX.1-Kontext-pro | **East US 2**, Global Standard | 2 | East US has no `gpt-image-*`; `gpt-image-2` is Global only; `gpt-image-2.5-*` region **UNVERIFIED** | Model regions |
| `text-embedding-3-large` (asset index, KB vectors) | **East US 2** | 2 | With the other models and the KB model connection | Model regions |
| Content Safety APIs (text + image moderation, Prompt Shields, protected material, groundedness **PREVIEW**, `jr-id-terms` blocklist) via the `ai-eus2` endpoint | **East US 2** | 2 | Every row ticked; same resource as the guardrails and deployments | Content Safety regions |
| Foundry guardrail `jr-guardrail` on every deployment | **East US 2** (follows the deployment: Global processing for Global deployments) | 2 | Guardrails follow the deployment type | Content Safety regions, "Guardrails in Foundry" |
| Foundry evaluations (batch, safety, Groundedness Pro, protected material) and tracing view | **East US 2** | 2 | Protected material evaluator exists only in eastus2 among candidates | Evaluation regions |
| Cloud AI Red Teaming agent (**PREVIEW**) | **East US 2** | 2 | Only eastus2 (and North Central US) | Evaluation regions |
| AI resource `ai-eus` (kind `AIServices`, no project): Vision multimodal embeddings 4.0 (image vector, dedupe, fidelity cosine) and Read 4.0 OCR (Slop Detector SLP-C07, OCR diff) | **East US** | 2 | Not in Indonesia Central; East US 2 absent from Image Analysis list | Image Analysis regions |
| `MAI-Image-2.6-Flash` engine (`image-mai`, **PREVIEW**, opt-in) on `ai-eus` | **East US** | 2 | Not in eastus2; replicate `jr-guardrail` to `ai-eus` | Model regions |
| Azure AI Search Basic: `jagarupa-assets` index, semantic ranker, Foundry IQ knowledge bases (enterprise brand books + UMKM playbook) | **Sweden Central** | 3 | Indonesia Central lacks semantic ranker, agentic retrieval, AI enrichment; eastus and eastus2 block new services | Search regions |
| Optional: Cohere Embed v3 Multilingual (serverless) | **East US 2** if used | 2 | Only if Vision embeddings disappoint; `embed-v-4-0` stays **UNVERIFIED** | Serverless availability |

Tier reached: **tier 1 for 7 services** (all app and data), **tier 2 for the Foundry and AI stack** (2 accounts), **tier 3 only for AI Search**.

### 3.1 How many Foundry / AI resources

A Foundry resource can only host deployments in its own region, so the number of AI accounts equals the number of regions where the chosen models and AI features live:

| Account | Region | Kind | Hosts | Project |
|---|---|---|---|---|
| `ai-eus2` | East US 2 | `AIServices` | All GPT, image, embedding deployments; guardrails; Content Safety; Agent Service; evaluations; red teaming | **Yes** (single Foundry project `jagarupa`) |
| `ai-eus` | East US | `AIServices` | Vision multimodal embeddings, Read OCR, optional `MAI-Image-2.6-Flash` engine deployment | No (called directly by `api` with managed identity) |

No Foundry resource in Sweden Central or Indonesia Central. AI Search in Sweden Central is not a Foundry resource; it reaches `ai-eus2` with its own managed identity.

Lean variant (1 account): drop `ai-eus` by using the vision GPT for OCR (less deterministic, see [20](20-anti-ai-slop.md) Q), pHash plus text embeddings for dedupe and no image vector (optional field, [14](14-multimodal-rag.md)), and drop the `MAI-Image-2.6-Flash` engine option (FLUX.2-pro and `gpt-image-2.5-*` stay in `ai-eus2`). Not recommended while SLP-C07 is a hard gate.

### 3.2 Same-region requirements and how the placement satisfies them

| Requirement | Applies? | How it is handled |
|---|---|---|
| Model deployments live in the Foundry resource region | Yes | Models in `ai-eus2` (East US 2) and `ai-eus` (East US) only |
| Guardrails and Content Safety with deployments | Yes | Guardrails attach to deployments in `ai-eus2`; Content Safety APIs called on the same `ai-eus2` endpoint, so same region by construction |
| Search AI enrichment (built-in skills billed through an attached Foundry resource) must be same region, **unless identity-based (keyless) connections are used** | Only if built-in billable skills are used | Use **keyless** (managed identity) connections everywhere; no attached billing resource needed in Sweden Central ([Search regions](https://learn.microsoft.com/azure/search/search-region-support), AI enrichment row) |
| Azure OpenAI embedding skill / vectorizer (Search to model) | No hard requirement; same region recommended for latency | Search (Sweden Central) calls `text-embedding-3-large` in `ai-eus2` with managed identity, role `Cognitive Services OpenAI User`. Our core index is push mode, so the vectorizer runs only for query-time vectorization |
| Foundry IQ knowledge base model connection (query planning, `low` effort, verbalization) | Not documented as same-region; **UNVERIFIED** | KB points to the `kb-model` deployment (`gpt-5.6-luna`, since GPT-6 is not a supported KB model) in `ai-eus2` via managed identity; verify in spike S4 |
| Vision multimodal embeddings skill / vectorizer in Search (**PREVIEW**) | Same region only for key-based billing; keyless has no requirement | Not used on the critical path: `api` calls Vision in `ai-eus` and pushes raw vectors ([14](14-multimodal-rag.md)); if the vectorizer is wanted, use a keyless connection |
| Foundry prompt agent to Foundry IQ KB (MCP / Search tool) | Cross-region not documented either way; **UNVERIFIED** | Project connection from `ai-eus2` to the Search endpoint in Sweden Central; verify in spike S4 |
| Search indexer reading the brand book from Blob | Same-region only matters for network-restricted storage (system identity + trusted service exception) | Blob in Indonesia Central with public endpoint + RBAC (no firewall) for the hackathon; Search system-assigned identity gets `Storage Blob Data Reader` on the `brandbook` container only |
| Foundry resource and its VNet (private networking) | Only with network-secured agents | Not used for the hackathon; for a pilot the VNet sits in East US 2 ([Agent Service private networking](https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions#regional-support-for-private-networking)) |
| Cosmos serverless single-region | Yes | One region (Indonesia Central); no geo-replica |

## 4. Resource topology

```
 Users in Indonesia (phone PWA, bank web studio)
        | HTTPS, SSE (local, low RTT)
        v
 +------------------------ INDONESIA CENTRAL (tier 1) ---------------------------+
 |  ACA environment (Consumption [+ D4 for premium ingress])                     |
 |    web (Next.js PWA)    api (FastAPI, Agent Framework, rembg)    mcp (mcp 2.2) |
 |  ACR   Key Vault   user-assigned managed identity (id-jagarupa)             |
 |  Blob (ZRS): raw/ library/ cutouts/ composed/ brandbook/                      |
 |  Cosmos DB NoSQL serverless: tenants brands rules_packs jobs events assets    |
 |                              usage_ledger                                     |
 |  Log Analytics + App Insights (OTel, jagarupa.* attrs, Foundry traces)      |
 +-----|-----------------------------|---------------------------|---------------+
       | 240 ms RTT                  | 237 ms RTT                | 204 ms RTT
       v                             v                           v
 +---- EAST US 2 (tier 2) ------+ +-- EAST US (tier 2) ----+ +-- SWEDEN CENTRAL (tier 3) --+
 | ai-eus2 (AIServices)         | | ai-eus (AIServices)    | | AI Search Basic             |
 |  project "jagarupa"        | |  Vision multimodal     | |  jagarupa-assets index    |
 |  gpt-image-2, gpt-image-1.5, | |  embeddings 4.0        | |  (hybrid + semantic ranker) |
 |  FLUX.2-pro, gpt-image-2.5-* | |  Read 4.0 OCR          | |  Foundry IQ KBs:            |
 |  gpt-6-luna, gpt-6-sol,      | |  MAI-Image-2.6-Flash   | |   enterprise brand books,   |
 |  gpt-5.6-luna (kb-model)     | |  (engine, PREVIEW)     | |   UMKM playbook             |
 |  text-embedding-3-large      | +------------------------+ +----|-------------|----------+
 |  jr-guardrail, Content Safety|        ^  8 ms                  |             |
 |  Prompt Shields, blocklists  |--------+                        | 107 ms      | indexer reads
 |  Agent Service prompt agent  |<--------------------------------+ (MI)        | brandbook/ from
 |  Evaluations, Red Teaming    |   KB model + embeddings calls                 | Indonesia Blob
 +------------------------------+   prompt agent -> KB tool                     v (204 ms)
```

RTT values are Azure backbone P50 between regions from [Azure network round-trip latency](https://learn.microsoft.com/azure/networking/azure-network-latency) (30 days ending 2026-07-30).

## 5. Cross-region data flows

| # | From > to | What crosses | Why | Mitigation / notes |
|---|---|---|---|---|
| F1 | `api` (IDC) > `ai-eus2` (EUS2) | Briefs, brand-kit text, system prompts, **product photos and style references** (base64, up to 16 inputs per edit), Guardian inputs (generated images), copy text | Image generation, vision critique, copywriting, embeddings | Send downscaled images (max 1536 px long edge); never send faces unless consented; `store: false` on Responses calls |
| F2 | `ai-eus2` > `api` | Generated images (base64 with C2PA), JSON verdicts, copy, vectors | Results | Written straight to IDC Blob / Cosmos |
| F3 | `api` (IDC) > `ai-eus2` Content Safety | User text, tool/MCP outputs, final composed image | G1, G3, G4 gates | Text chunks up to 10K chars; images max 4 MB |
| F4 | `api` (IDC) > `ai-eus` (EUS) | Library photos, crops of the product, base images and composed assets (pixels) | Multimodal embeddings, Read OCR | Regional processing in East US (Vision is not a Global deployment type) |
| F5 | `api` (IDC) > Search (SWC) | Index documents: tenant id, asset id, Blob path, verbalized caption, tags, OCR tokens, text vector (3072 d), image vector (1024 d), quality score; queries | Smart Asset Library, find similar, style refs | **No image bytes, no personal data** in the index; Blob path only; SAS minted in IDC on read |
| F6 | Search (SWC) > `ai-eus2` (EUS2) | Query text for vectorization and KB planning; brand-book chunks for verbalization at ingest | Foundry IQ, query-time vectorizer | Managed identity, keyless |
| F7 | Search indexer (SWC) > Blob (IDC) | Enterprise brand book PDF and `brand-rules.md`, UMKM playbook | KB knowledge source | Read-only role scoped to `brandbook/` |
| F8 | Foundry prompt agent (EUS2) > Search KB (SWC) | User question, retrieved passages | "Ask the brand book" | Agent thread data stored in East US 2 |
| F9 | Foundry project (EUS2) > App Insights (IDC) | Trace spans (may include prompts) | Tracing | Content recording off by default; turn on only for the demo tenant |
| F10 | Eval / red-team runs (EUS2) | Golden-set briefs, generated outputs, scores | Evaluation proof | Fictional data only |

## 6. Data residency

**Stays in Indonesia at rest:** original UMKM photos and logos, cutouts, every generated and composed asset (including raw outputs with C2PA), `brandbook.md` and brand-book PDFs, all Cosmos records (tenants, brand kits, rules packs, jobs and events, asset records with approvals, usage ledger) with residency-restricted Local/Zone backups, secrets, logs and traces, container images.

**Leaves Indonesia, and why:**

| Data | Where | Transient or at rest | Why it must leave |
|---|---|---|---|
| Prompts, photos, references, generated images, copy (F1 to F3) | Processed in **any Azure region where the model is deployed** (Global Standard); with Data Zone Standard, anywhere **in the US** | Transient for inference. Stored at rest in the **US geography** only where a stateful feature stores it (abuse monitoring store, Agent Service threads, uploaded files, eval data) | No Foundry, Azure OpenAI or Content Safety in Indonesia Central. `gpt-image-2` has no Data Zone or Regional option |
| Image pixels for embeddings and OCR (F4) | East US | Transient (per-call API; no storage feature used) | No Azure Vision in Indonesia Central |
| Asset metadata, captions, OCR text, vectors, brand-book and playbook chunks (F5 to F7) | **Sweden Central (EU)** | **At rest** in the Search index | Semantic ranker and agentic retrieval missing in Indonesia Central; eastus / eastus2 block new Search services |
| "Ask the brand book" conversations (F8) | East US 2 | At rest ("data is stored in the same region as the endpoint") | Agent Service not in Indonesia Central |
| Golden set, eval and red-team results (F10) | East US 2 | At rest in the project | Evaluations not in Indonesia Central |

Microsoft Learn: "For both Global and DataZone deployment types, any data stored at rest, such as uploaded data, and including the abuse monitoring data store created for Global and DataZone deployments, is stored in the customer-designated geography. Only the location of processing is affected" ([data privacy](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy)). For `ai-eus2` that geography is the **United States**. The deployment-types page adds that Data Zone processes "only within the Microsoft-specified data zone (US, EU, or Asia Pacific (APAC))" ([deployment types](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types)); an APAC data zone exists, but Indonesia Central is not a member of any model region table, and our models have no APAC Data Zone deployment in the regions we are allowed to use.

Implications and rules for JagaRupa:

- **Hackathon:** fictional brands and consented demo photos only; residency is a slide, not a blocker.
- **Pilot (UU PDP No. 27/2022):** the product sends UMKM product photos and business text abroad for processing, and stores derived metadata in the EU. Keep personal data out (no customer faces, phone numbers or addresses in photos sent to models or indexed), add consent text covering cross-border processing, document the transfer basis, and prefer **Data Zone Standard (US)** for chat and embeddings so processing is bounded to one jurisdiction. Not legal advice; validate with Legal.
- **Bank tier:** a bank pilot may require stricter terms (OJK outsourcing and data location expectations). Options: Data Zone for text models, `gpt-image-1.5` Data Zone Standard instead of `gpt-image-2` (quality trade-off, access state per [10](10-foundry-image-models.md)), and apply for modified abuse monitoring. Re-check quarterly whether Foundry reaches Indonesia Central.

## 7. Latency notes

| Hop | P50 RTT | Effect |
|---|---|---|
| User (Jakarta, 4G) to ACA / Blob in Indonesia Central | Local, typically tens of ms (not measured) | Photo uploads and SSE are faster than with Sweden Central (204 ms from Indonesia Central) |
| Indonesia Central to East US 2 / East US | 240 / 237 ms | Adds about 0.25 s per model call; a UMKM run with about 20 to 40 sequential calls gains about 5 to 10 s, versus 10 to 60 s per image call |
| Indonesia Central to Sweden Central | 204 ms | Asset search and KB retrieve: about 0.2 s extra per query |
| Sweden Central to East US 2 | 107 ms | Inside Foundry IQ retrieve (planning, vectorization): about 0.1 to 0.3 s |
| East US to East US 2 | 8 to 9 ms | Negligible |
| Indonesia Central to Southeast Asia (not used) | 17 ms | Reference for open question Q1 |

Mitigations: batch parallel calls (Guardian criteria, multiple crops), keep HTTP/2 keep-alive pools to each AI endpoint, cache `BrandContext` per run (already in L4), upload photo bytes once to the model per run.

## 8. Cost notes

| Item | Indonesia Central | Comparison | Source |
|---|---|---|---|
| ACA vCPU active | USD 0.000028 / vCPU-s | 0.000024 in Sweden Central and East US 2 (about +17%) | Retail Prices API, 2026-09-29 |
| Cosmos DB serverless | USD 0.2565 / 1M RU | 0.305 Sweden Central, 0.25 East US 2 | Same |
| Blob Hot LRS | USD 0.018 / GB-month | 0.0184 Sweden Central and East US 2 | Same |
| Inter-region data transfer out | USD 0.072 / GB (meter "Standard Inter-Region Data Transfer") | 0.02 / GB from East US 2 | Same; intercontinental rates **UNVERIFIED**, check the [bandwidth pricing](https://azure.microsoft.com/pricing/details/bandwidth/) page |
| Model tokens and images | Global Standard price is the same whatever the resource region; Data Zone is priced separately (typically higher, **UNVERIFIED** delta) | | [Azure OpenAI pricing](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/) |
| AI Search Basic (Sweden Central) | Unchanged from [17](17-platform-and-deploy.md) | | |

Hackathon impact: egress is noise (1,000 photos at about 2 MB each is about 2 GB, about USD 0.15); the +17% ACA rate changes the USD 25 to 45 estimate by about USD 1. For a pilot, image traffic to East US 2 dominates egress: estimate 3 to 5 MB per asset round trip.

## 9. Bicep parameterization

One resource group (metadata location `indonesiacentral`), one location parameter per module:

```bicep
@description('App and data tier (tier 1)')
param appLocation string = 'indonesiacentral'
@description('Primary Foundry resource, project, models, guardrails, evals (tier 2)')
param aiLocation string = 'eastus2'
@description('Vision embeddings + OCR + optional MAI-Image-2.6-Flash engine (tier 2)')
param visionLocation string = 'eastus'
@description('AI Search + Foundry IQ (tier 3)')
param searchLocation string = 'swedencentral'
@allowed([ 'GlobalStandard', 'DataZoneStandard' ])
param textModelSku string = 'GlobalStandard'
param imageModelSku string = 'GlobalStandard' // gpt-image-2 supports GlobalStandard only

module aca 'core/host/aca-env.bicep'        = { name: 'aca',    params: { location: appLocation } }
module acr 'core/host/acr.bicep'            = { name: 'acr',    params: { location: appLocation } }
module storage 'core/storage/blob.bicep'    = { name: 'blob',   params: { location: appLocation, sku: 'Standard_ZRS' } }
module cosmos 'core/data/cosmos.bicep'      = { name: 'cosmos', params: { location: appLocation, serverless: true } }
module kv 'core/security/keyvault.bicep'    = { name: 'kv',     params: { location: appLocation } }
module monitor 'core/monitor/monitoring.bicep' = { name: 'mon', params: { location: appLocation } }
module ai 'core/ai/foundry.bicep'           = { name: 'ai',     params: { location: aiLocation, textSku: textModelSku, imageSku: imageModelSku } }
module vision 'core/ai/vision.bicep'        = { name: 'vision', params: { location: visionLocation } }
module search 'core/search/search.bicep'    = { name: 'search', params: { location: searchLocation, sku: 'basic', semanticSearch: 'free' } }
```

Notes:

- `azd` templates such as `get-started-with-ai-agents` constrain `AZURE_LOCATION` with `@allowed` and use it for every module; replace that with the four parameters above and map them to azd env vars (`AZURE_LOCATION`, `AZURE_AI_LOCATION`, `AZURE_VISION_LOCATION`, `AZURE_SEARCH_LOCATION`).
- Role assignments are cross-region but same subscription: `api` identity gets `Cognitive Services OpenAI User` + `Cognitive Services User` on both AI accounts, `Search Index Data Contributor` on Search, Cosmos data-plane role, `Storage Blob Data Contributor`; Search system identity gets `Cognitive Services OpenAI User` on `ai-eus2` and `Storage Blob Data Reader` on `brandbook/`.
- Deploy image models serially (`@batchSize(1)`) as in [17](17-platform-and-deploy.md).
- A policy `allowedLocations` on the event subscription must include all four regions (open question).

## 10. Fallbacks

Each fallback keeps the priority order and changes only one parameter.

| Failure on day 0 | Fallback | Tier after fallback |
|---|---|---|
| Indonesia Central capacity or subscription policy blocks ACA / Cosmos / Storage | `appLocation = eastus2` (co-locate with AI) | 2 |
| Cosmos serverless not offered in Indonesia Central at creation | Cosmos provisioned autoscale (max 1000 RU/s) in Indonesia Central; price per the Cosmos pricing page | 1 |
| `gpt-image-2` quota too low in East US 2 | Second deployment in `ai-eus2`, then the next engine in `IMAGE_MODEL_FALLBACK_ORDER` (`gpt-image-2.5-flare`, `FLUX.2-pro`, then `MAI-Image-2.6-Flash` on `ai-eus`, [22](22-model-selection.md)); last resort a third account in Sweden Central (`gpt-image-2`) | 2, then 3 |
| `gpt-image-2` unavailable to the subscription | `gpt-image-1.5` or FLUX.1-Kontext-pro in East US 2 | 2 |
| Vision in East US unavailable | Vision in Sweden Central (`visionLocation = swedencentral`), or GPT OCR + no image vector | 3 |
| Search creation fails in Sweden Central | No in-policy region left (Indonesia Central lacks features, eastus / eastus2 blocked). Ask the user to approve Southeast Asia or Central US (both full feature set, not high demand) | Out of policy |
| Cross-region KB model connection fails (S4) | Add a small `AIServices` account in Sweden Central with `gpt-5.6-luna` (Sweden Central availability **UNVERIFIED**) + `text-embedding-3-large` for the KB only | 3 |
| Foundry project cannot export traces to Indonesia Central App Insights | Second App Insights in East US 2 for Foundry traces only | 2 |

## Decisions and open questions

- **Decision:** per-service placement: app and data tier in **Indonesia Central**; Foundry, models, guardrails, Content Safety, evaluations and red teaming in **East US 2**; Vision embeddings, OCR and the optional `MAI-Image-2.6-Flash` engine in **East US**; AI Search + Foundry IQ in **Sweden Central**.
- **Decision:** 2 AI accounts (`ai-eus2` with the only Foundry project, `ai-eus` without a project) + 1 Search service; keyless managed identity on every cross-region hop.
- **Decision:** Global Standard for the hackathon (quota, and the only option for `gpt-image-2`); `textModelSku` parameter switches chat and embeddings to Data Zone Standard (US) for a pilot.
- **Decision:** Search index holds derived metadata and vectors only; image bytes and personal data never leave Indonesia at rest.
- **Decision:** East US 2 over East US for the primary Foundry resource because East US has no `gpt-image-*` models, no Groundedness Pro or protected material evaluators, and no cloud red teaming.
- Open Q1: Search is the only tier 3 service and the only EU hop. Southeast Asia (17 ms from Indonesia Central, full Search feature set, APAC) or Central US (full features, not high demand, US like the models) would both beat Sweden Central on latency or residency story. Approve an exception?
- Open Q2: Does the event subscription allow Indonesia Central and four regions (allowed-locations policy, quota per region)?
- Open Q3: Is the Foundry IQ knowledge base happy with a model connection and a prompt-agent connection across regions (Sweden Central to East US 2)? Spike S4 answers this.
- Open Q4: Can a Foundry project in East US 2 send traces to App Insights in Indonesia Central? Check during spike S4 (extended, about 10 min).
- Open Q5: Is Basic tier offered for new Search services in Sweden Central on day 0 (capacity can change)?
- Open Q6: Pilot residency stance: Data Zone US for text models, and is Global Standard acceptable for `gpt-image-2`?
- Open Q7: Is `gpt-image-2.5-*` deployable in East US 2 (not in any region table yet)?

## Risks

- **Multi-region wiring (M likelihood, M impact):** four regions, cross-region role assignments and endpoints raise misconfiguration risk. Mitigation: region parameters per module, one smoke test per endpoint in `postprovision`, keyless everywhere.
- **Cross-region Foundry IQ (M, H):** KB model connection or prompt-agent-to-KB connection may not work cross-region (**UNVERIFIED**). Mitigation: spike S4 on day 0; fallback small AI account in Sweden Central.
- **Search capacity (L, H):** Sweden Central could join the "high demand" list; no in-policy alternative remains. Mitigation: create Search first on day 0; pre-approve an out-of-policy fallback (Q1).
- **Indonesia Central maturity (M, M):** newer region; SKU gaps can surface at creation time (for example Cosmos serverless, Search Basic). Mitigation: `azd provision` on day 0 with per-module fallbacks (section 10).
- **Residency overstated (M, H for the pitch):** saying "data stays in Indonesia" is wrong: inference runs in the US or globally and the Search index is in the EU. Mitigation: pitch wording "originals and outputs are stored in Indonesia; AI processing runs in Microsoft's US and EU regions".
- **Latency (L, M):** about 0.25 s per model call and 0.2 s per search from Indonesia Central. Mitigation: parallel calls, connection reuse, caching; still small next to image calls.
- **Quota split (M, M):** quotas are per region, subscription and model; `gpt-image-2` quota requests target East US 2 (S10 update).
- **Preview features (M, M):** groundedness, task adherence, red teaming, Vision vectorizer and KB planning remain **PREVIEW**; unchanged from [18](18-risks-and-spikes.md).
- **Retirement:** Image Analysis 4.0 (embeddings, Read) retires 2028-09-25; fine for the hackathon and a 2027 pilot.

## Sources

Microsoft Learn (fetched 2026-09-29):

- Region availability for Foundry Models sold by Azure: https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
- Deployment types (Global, Data Zone, Standard; data at rest): https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types
- Data, privacy, and security for Models sold by Azure: https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy
- Microsoft Foundry feature availability across regions (Foundry project regions): https://learn.microsoft.com/azure/foundry/reference/region-support
- Foundry Agent Service limits, quotas, and regions: https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions
- Content Safety region availability (Foundry guardrails and standalone): https://learn.microsoft.com/azure/ai-services/content-safety/region-availability
- Evaluation regions, limits, and virtual network: https://learn.microsoft.com/azure/foundry/concepts/evaluation-regions-limits-virtual-network
- AI Red Teaming agent (region support): https://learn.microsoft.com/azure/foundry/how-to/develop/run-scans-ai-red-teaming-agent
- Azure AI Search regions list: https://learn.microsoft.com/azure/search/search-region-support
- Agentic retrieval overview: https://learn.microsoft.com/azure/search/agentic-retrieval-overview
- Generate embeddings (same region not required): https://learn.microsoft.com/azure/search/vector-search-how-to-generate-embeddings
- Configure a vectorizer (best practices): https://learn.microsoft.com/azure/search/vector-search-how-to-configure-vectorizer
- Azure Vision multimodal embeddings skill (supported regions): https://learn.microsoft.com/azure/search/cognitive-search-skill-vision-vectorize
- Image Analysis overview and region availability: https://learn.microsoft.com/azure/ai-services/computer-vision/overview-image-analysis
- OCR (Read) overview: https://learn.microsoft.com/azure/ai-services/computer-vision/overview-ocr
- Serverless API model availability (Cohere): https://learn.microsoft.com/azure/machine-learning/concept-endpoint-serverless-availability
- Container Apps workload profiles: https://learn.microsoft.com/azure/container-apps/workload-profiles-overview
- Cosmos DB serverless: https://learn.microsoft.com/azure/cosmos-db/serverless
- Azure regions list (Indonesia Central: Jakarta, 3 zones, no pair): https://learn.microsoft.com/azure/reliability/regions-list
- Azure network round-trip latency statistics: https://learn.microsoft.com/azure/networking/azure-network-latency

Other evidence (2026-09-29):

- ARM provider metadata via Azure CLI (read-only): `az provider show -n <namespace>` for `Microsoft.CognitiveServices`, `Microsoft.Search`, `Microsoft.App`, `Microsoft.DocumentDB`, `Microsoft.Storage`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Insights`, `Microsoft.ContainerRegistry`, `Microsoft.MachineLearningServices`; `az cognitiveservices account list-skus --location indonesiacentral`; `az containerapp env workload-profile list-supported -l indonesiacentral`; `az cosmosdb locations show --location "Indonesia Central"`.
- Azure Retail Prices API: https://prices.azure.com/api/retail/prices (ACA, Cosmos serverless, Blob, Bandwidth meters for `indonesiacentral`, `swedencentral`, `eastus2`).
- Azure products by region (for live confirmation before a pilot): https://azure.microsoft.com/explore/global-infrastructure/products-by-region/

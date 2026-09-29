# 11. Foundry IQ for JagaRupa (brand book knowledge base)

> Scope: what Foundry IQ is, how to stand up a knowledge base (KB) over the brand book PDF in Blob, and how the Brand Guardian and Art Director should query it. Researched 2026-09-29 against Microsoft Learn (Foundry IQ FAQ, agentic retrieval docs, `foundry-iq-connect`) and PyPI. Items marked **PREVIEW**, **REGION-LIMITED**, or **ACCESS APPROVAL** need a day-0 check.

> **Update 2026-09-29:** Foundry IQ knowledge bases **do not list GPT-6 as a supported KB model** (the list ends at `gpt-5.6-*`, Search API `2026-08-01-preview`). The KB model is therefore a dedicated deployment **`kb-model` = `gpt-5.6-luna`**, the only text model outside GPT-6; the rest of the app uses GPT-6 (`chat` = `gpt-6-luna`, `vision-judge` = `gpt-6-sol`). The prompt agent `jr-brand-agent` runs on `chat`; if Foundry Agent Service does not accept GPT-6 (**UNVERIFIED**), point it at `kb-model`. Search lives in Sweden Central per [21](21-region-placement.md). The KB model examples below now use `kb-model`; the supported-models row is kept as researched. See [22-model-selection](22-model-selection.md).

## TL;DR

- **Foundry IQ = Azure AI Search agentic retrieval + Foundry integration.** A *knowledge base* groups one or more *knowledge sources* behind one endpoint. The agentic retrieval engine (optionally LLM-assisted) plans subqueries, runs them in parallel, semantically reranks, and returns grounding data with references. Azure AI Search is **required**; Foundry Agent Service is **not**. ([FAQ](https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq))
- **GA vs preview split is by REST API version.** `2026-04-01` (GA) = GA knowledge source types, **minimal** effort, **extractive only**. `2026-08-01-preview` = LLM query planning, answer synthesis, `low`/`medium`/`auto` reasoning effort, `messages` input. **Both portals expose preview-only schemas.** ([overview](https://learn.microsoft.com/azure/search/agentic-retrieval-overview#feature-availability))
- Every KB is also an **MCP server** exposing one tool, `knowledge_base_retrieve`, at `https://<search>.search.windows.net/knowledgebases/<kb>/mcp?api-version=...`. Foundry agents consume it through a `RemoteTool` project connection using the project managed identity. ([connect](https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect))
- **Region blocker:** **Indonesia Central does not support agentic retrieval** (no semantic ranker, no AI enrichment either). Use **Southeast Asia** (supports agentic retrieval and `medium` effort) or a US/EU hub region co-located with the image model. ([regions](https://learn.microsoft.com/azure/search/search-region-support))
- **Recommendation for JagaRupa:** one Blob knowledge source over the brand book container, one KB `jagarupa-brandbook-kb`, **extractive output**, reasoning effort **`low`** by default (per-request `minimal` for cheap lookups). The workflow's Brand Knowledge step calls the **retrieve REST/SDK directly** (deterministic, cacheable), and we also register the KB's MCP endpoint on a Foundry prompt agent so Foundry IQ is visible in the portal demo.

## Status flags (as of 2026-09-29)

| Capability | Status | Notes |
|---|---|---|
| Knowledge base + indexed knowledge sources (Blob, OneLake, SharePoint indexed, search index) | GA in `2026-04-01` for GA source types, minimal extractive only | Portal objects may use preview schemas and need migration ([migrate](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-migrate)) |
| LLM query planning, answer synthesis, `low`/`medium`/`auto` effort, multi-turn `messages` | **PREVIEW** (`2026-08-01-preview`) | Default effort when unset is `low` ([reasoning effort](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-set-retrieval-reasoning-effort)) |
| `medium` reasoning effort | **PREVIEW, REGION-LIMITED** | Includes Southeast Asia, Japan East, Korea Central, East US/East US 2, Sweden Central, etc. |
| `auto` reasoning effort | **PREVIEW** | Needs a model on the KB; all agentic-retrieval regions |
| KB MCP endpoint (`knowledge_base_retrieve`) | GA or preview depending on the `api-version` in the URL | Foundry doc uses `2026-08-01-preview` |
| `RemoteTool` project connection with `ProjectManagedIdentity` | **PREVIEW** | Created via ARM `2025-10-01-preview` |
| Remote SharePoint KS, web KS (Grounding with Bing) | **PREVIEW** | Remote SharePoint needs M365 Copilot license per user |
| Image serving (`assetStore`) | **PREVIEW** | Not compatible with `ingestionPermissionOptions` |
| `contentExtractionMode: standard` (Content Understanding) | **REGION-LIMITED** | Needs a Foundry resource in a Content Understanding region |
| Automatic per-language analyzers | **PREVIEW** | **Bahasa Indonesia is not in the supported list** (English, Japanese, French, Spanish, German, Dutch, Italian, PT, ZH, KO) |
| Query-planning models | gpt-4o/4.1 families **deprecated**; gpt-5, gpt-5-mini, gpt-5.1/5.2/5.4/5.5/5.6 series supported | Full list in [create KB](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base#supported-models) |

## Concepts

### Knowledge base vs knowledge source

| Object | What it is | Key properties |
|---|---|---|
| **Knowledge source** | Connection to content. **Indexed** (ingests into a search index; auto chunking, vectorization, metadata, ACL sync) or **remote** (queried live at retrieval time, nothing stored) | `kind`, `description` (used by the planner for source selection), ingestion params |
| **Knowledge base** | Top-level retrieval endpoint that references 1..N knowledge sources | `retrievalInstructions`, `retrievalReasoningEffort`, `outputMode` (`extractiveData` or `answerSynthesis`), `answerInstructions`, `models` (LLM for planning/synthesis), `retrieveDefaults` |

Supported sources ([FAQ](https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq#what-knowledge-sources-are-supported)):

| Source | Type | Notes |
|---|---|---|
| Azure Blob Storage / ADLS Gen2 | Indexed | Generates data source + skillset + index + indexer from a container. Our choice. |
| OneLake | Indexed | Fabric lakehouse files |
| SharePoint | Indexed or **remote (preview)** | Remote uses Copilot Retrieval API, enforces ACLs and Purview labels |
| Existing search index | Indexed | Wrap an index you already own (for example `jagarupa-assets` from doc 14) |
| Web (Grounding with Bing) | Remote, **preview** | Requires an LLM and answer synthesis |

### Agentic retrieval engine

Pipeline ([overview](https://learn.microsoft.com/azure/search/agentic-retrieval-overview#architecture-and-workflow)):

1. App or agent calls `retrieve` (or the MCP tool) with a query or chat messages.
2. **Query planning** (only at `low`/`medium`): LLM decomposes into subqueries and picks sources, guided by source descriptions and `retrievalInstructions`.
3. Subqueries run **in parallel** (keyword, vector, or hybrid), each **semantically reranked** (L2). Chunks under reranker score 2.5 are dropped; up to 200 chunks returned.
4. Merge into one response. Optional `activity` log and `references` array.

Reasoning effort levels ([doc](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-set-retrieval-reasoning-effort)):

| Level | LLM? | Behavior | Limits |
|---|---|---|---|
| `minimal` | No | Direct text/vector search over **all** sources, no expansion | Extractive only, up to 10 sources, no synthesis, no web |
| `low` (default) | Yes | One pass of planning + source selection | Up to 3 sources/subqueries (older API), 5,000 answer tokens, 50 docs for ranking |
| `medium` | Yes | Adds semantic classifier (L3) and **one** follow-up iteration if results are weak | Up to 5 sources/subqueries, 10,000 answer tokens, **REGION-LIMITED** |
| `auto` | Yes | Lightweight pass first, escalates up to `medium` only if needed | Preview API only |

### Relation to Azure AI Search

- Foundry IQ is a product surface; **agentic retrieval** in Azure AI Search is the engine. Everything lives on your Search service (KBs, knowledge sources, generated indexes). Deleting the Foundry agent or connection does **not** delete the KB.
- Search service needs **Basic tier or higher** if it uses a managed identity to call models (free tier cannot). Free tier still gets agentic retrieval in some regions but is capped at 3 KBs / 3 sources.
- Classic Search queries still work on the generated index. Useful for debugging with Search Explorer.

## Create a KB over a PDF in Blob

### Prerequisites and roles

| Principal | Role | Scope | Why |
|---|---|---|---|
| You (builder) | Search Service Contributor + Search Index Data Contributor | Search service | Create KS/KB (keyless) |
| Search service managed identity | Storage Blob Data Reader | Storage account | Indexer reads PDF |
| Search service managed identity | Cognitive Services User | Foundry/AOAI resource | Embeddings, image verbalization, query planning |
| Foundry project managed identity | Search Index Data Reader | Search service | Agent reads KB via MCP |
| You | Foundry Project Manager | Foundry resource | Create the `RemoteTool` project connection |
| You / app | Foundry User | Foundry resource | Create and run agents |

Model deployments needed: an embedding model (for example `text-embedding-3-large`), and a chat model supported for planning and image verbalization (JagaRupa: deployment `kb-model` = `gpt-5.6-luna`, because GPT-6 is not a supported KB model). Enable RBAC on the Search service and a system-assigned identity on both Search and the Foundry project.

### Option A: Portal (fastest, preview schemas)

1. Foundry portal (New Foundry toggle on) > project > **Build** > **Knowledge** tab.
2. Create or connect a Search service in an agentic-retrieval region.
3. Add knowledge source: **Azure Blob Storage**, container `brandbook`, pick embedding model, enable image verbalization with the chat model.
4. Configure KB properties: retrieval instructions, reasoning effort, output mode (extractive).
5. **Agents** tab > create agent > connect the KB > test in playground.

Azure portal also has an agentic retrieval wizard for KS/KB, but agent wiring must happen in Foundry or code. ([What is Foundry IQ, workflow](https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq#workflow))

### Option B: Python SDK (`azure-search-documents`, preview package for `2026-08-01-preview`)

`pip install --pre azure-search-documents azure-identity` (stable `12.0.0` = GA API; `12.1.0b2`, 2026-08-28, for preview features).

```python
from azure.identity import DefaultAzureCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    AzureBlobKnowledgeSource, AzureBlobKnowledgeSourceParameters, KnowledgeBaseAzureOpenAIModel,
    AzureOpenAIVectorizerParameters, KnowledgeSourceContentExtractionMode, KnowledgeBase, KnowledgeSourceReference,
)
from azure.search.documents.knowledgebases.models import (
    KnowledgeSourceIngestionParameters, KnowledgeSourceAzureOpenAIVectorizer, KnowledgeSourceNetworkAccessMode,
    KnowledgeRetrievalLowReasoningEffort, KnowledgeRetrievalOutputMode,
)

idx = SearchIndexClient(endpoint=SEARCH_ENDPOINT, credential=DefaultAzureCredential())
chat = AzureOpenAIVectorizerParameters(resource_url=AOAI, deployment_name="kb-model", model_name="gpt-5.6-luna")
emb = AzureOpenAIVectorizerParameters(resource_url=AOAI, deployment_name="te3l", model_name="text-embedding-3-large")

idx.create_or_update_knowledge_source(AzureBlobKnowledgeSource(
    name="brandbook-ks",
    description="Bank Nusantara brand book: logo usage, palette hex codes, typography, tone of voice, "
                "photography rules, OJK/LPS disclaimers, do and don't examples.",
    azure_blob_parameters=AzureBlobKnowledgeSourceParameters(
        connection_string="ResourceId=/subscriptions/.../storageAccounts/<acct>;",  # managed identity
        container_name="brandbook",
        is_adls_gen2=False,
        ingestion_parameters=KnowledgeSourceIngestionParameters(
            network_access_mode=KnowledgeSourceNetworkAccessMode.PUBLIC,
            disable_image_verbalization=False,               # describe logo pages, swatches, do/don't images
            chat_completion_model=KnowledgeBaseAzureOpenAIModel(azure_open_ai_parameters=chat),
            embedding_model=KnowledgeSourceAzureOpenAIVectorizer(azure_open_ai_parameters=emb),
            content_extraction_mode=KnowledgeSourceContentExtractionMode.MINIMAL,
        ),
    ),
))

idx.create_or_update_knowledge_base(KnowledgeBase(
    name="jagarupa-brandbook-kb",
    knowledge_sources=[KnowledgeSourceReference(name="brandbook-ks")],
    models=[KnowledgeBaseAzureOpenAIModel(azure_open_ai_parameters=chat)],
    retrieval_instructions="Always use brandbook-ks. Prefer exact rules (hex codes, clear-space ratios, "
                           "mandatory disclaimer text) over general guidance.",
    output_mode=KnowledgeRetrievalOutputMode.EXTRACTIVE_DATA,
    retrieval_reasoning_effort=KnowledgeRetrievalLowReasoningEffort(),
))
```

Shape based on the Python pivots of [blob KS](https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-blob?pivots=python) and [create KB](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base?pivots=python); import locations checked against the `azure-search-documents 12.1.0b2` wheel (the Learn sample imports `KnowledgeSourceIngestionParameters` and `KnowledgeSourceAzureOpenAIVectorizer` from `indexes.models`, but in `12.1.0b2` they are exported from `knowledgebases.models`). `KnowledgeRetrievalOutputMode.EXTRACTIVE_DATA` (`"extractiveData"`) confirmed in the `12.1.0b2` wheel.

Then poll `get_knowledge_source_status("brandbook-ks")` until `lastSynchronizationState.endTime` is set and `itemsUpdatesFailed == 0`.

### Option C: REST (`2026-08-01-preview`)

```http
PUT {{search}}/knowledgebases/jagarupa-brandbook-kb?api-version=2026-08-01-preview
Authorization: Bearer {{token}}   # scope https://search.azure.com/.default

{
  "name": "jagarupa-brandbook-kb",
  "knowledgeSources": [{ "name": "brandbook-ks" }],
  "models": [{ "kind": "azureOpenAI",
     "azureOpenAIParameters": { "resourceUri": "{{aoai}}", "deploymentId": "kb-model", "modelName": "gpt-5.6-luna" } }],
  "outputMode": "extractiveData",
  "retrievalReasoningEffort": { "kind": "low" },
  "retrieveDefaults": { "maxRuntimeInSeconds": 30, "maxOutputDocuments": 8, "maxOutputSizeInTokens": 6000 }
}
```

`retrieveDefaults` is **PREVIEW** and caps latency and token budget for every call.

## How agents consume a KB

Three supported paths. Pick per caller.

| Path | Who calls | Auth | Best for |
|---|---|---|---|
| **1. Retrieve action** (REST or `KnowledgeBaseRetrievalClient`) | Our code | Bearer token for `https://search.azure.com/.default`, identity needs Search Index Data Reader | Deterministic workflow steps, caching, full `activity` + `references` |
| **2. MCP tool on a Foundry prompt agent** | Foundry Agent Service | `RemoteTool` project connection, `ProjectManagedIdentity`, audience `https://search.azure.com/` | Portal demo, agent decides when to retrieve |
| **3. Agent Framework** | Our Python agents | `MCPStreamableHTTPTool` with bearer header, or `AzureAISearchContextProvider(mode="agentic", knowledge_base_name=...)` (package `agent-framework-azure-ai-search`, **beta** `1.0.0b260910`) | Local agents that should pull brand context automatically |

### Path 2 details (Foundry Agent Service)

1. Create a project connection (ARM, **preview**):

```json
PUT https://management.azure.com{project_resource_id}/connections/brandbook-kb-mcp?api-version=2025-10-01-preview
{ "properties": {
    "authType": "ProjectManagedIdentity", "category": "RemoteTool",
    "target": "https://<search>.search.windows.net/knowledgebases/jagarupa-brandbook-kb/mcp?api-version=2026-08-01-preview",
    "isSharedToAll": true, "audience": "https://search.azure.com/", "metadata": { "ApiType": "Azure" } } }
```

2. Attach an MCP tool (`azure-ai-projects>=2.0.0`, latest `2.7.0`):

```python
MCPTool(server_label="brandbook", server_url=mcp_endpoint, require_approval="never",
        allowed_tools=["knowledge_base_retrieve"], project_connection_id="brandbook-kb-mcp")
```

`knowledge_base_retrieve` is the **only** KB tool supported in Foundry Agent Service. Hub-based projects are **not** supported. For per-user ACL filtering, forward a user token in `x-ms-query-source-authorization` via structured inputs (not needed for a public brand book). ([connect](https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect))

### Citations format

- **Retrieve action (extractive):** `response[0].content[0].text` is a JSON-encoded array: `[{"ref_id":"0","title":"...","content":"..."}]` (fields = semantic config fields). The `references` array has `type`, `id` (the `ref_id` to cite), `activitySource`, `docKey`, `sourceData`, and **preview** `citationUrl`. ([retrieve](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve#review-the-response))
- **MCP tool result:** only `result.content[].text` with the same JSON string. No `activity` or `references` envelope.
- **Foundry agent answers:** Microsoft's sample instructions ask the model to render `【message_idx:search_idx†source_name】`. Blob sources return the original document URL as citation; search-index sources fall back to the KB MCP endpoint.
- **For JagaRupa:** we want **rule ids**, not prose citations. Ask Guardian to cite `ref_id` per rubric criterion and store `{ref_id, docKey, page}` in the verdict JSON so the UI can show "violates Brand Book p.14: logo clear space".

## Costs

- **Azure AI Search:** agentic retrieval is **token billed** (subquery execution + semantic ranking). Free plan gives a monthly token allowance; switch to the standard plan for pay-as-you-go. Plus the Search tier itself (Basic or higher recommended). ([billing](https://learn.microsoft.com/azure/search/agentic-retrieval-overview#billing))
- **Azure OpenAI:** query planning, answer synthesis, image verbalization at ingest, and embeddings are billed as normal model tokens.
- **Foundry Agent Service:** no charge for agent instances; you pay model and tool usage.
- Microsoft's worked example: 2,000 retrievals x 3 subqueries x 50 chunks x 500 tokens ≈ **$4.32** total (reranking plus gpt-4o-mini planning). A hackathon demo with a single ~40-page brand book will stay well inside free allowances; the main cost is ingestion-time image verbalization (one chat call per embedded image).
- Cost levers: `minimal` effort for known-shape lookups, fewer sources, `maxOutputDocuments`, and caching per campaign.

## Limits (selected)

| Limit | Value |
|---|---|
| KBs / knowledge sources per service | Free 3/3, Basic 5 or 15, S1 50, S2/S3 200 |
| Knowledge sources per KB | Free 3, Basic 5 or 10, S1+ 10 |
| `maxRuntimeInSeconds` | min 10, default 90, max 600 |
| Extractive response | up to 200 chunks above reranker 2.5 |
| Generated objects | Fixed names derived from the KS name; do not edit them |

Source: [agentic retrieval limits](https://learn.microsoft.com/azure/search/search-limits-quotas-capacity#agentic-retrieval-limits).

## Recommended setup for JagaRupa

**Region:** Search service in **Southeast Asia** (agentic retrieval + `medium` + semantic ranker) unless the image model forces a US/EU region; then put Search in the same region as the Foundry resource to keep one managed identity story. Do **not** pick Indonesia Central for Search.

**Content prep (30 min, high leverage):**
- Keep the brand book PDF, and add a small **`brand-rules.md`** in the same container that restates machine-checkable rules as numbered items: `R-LOGO-01 clear space = 0.5x logo height`, `R-COL-01 primary #0B3D91`, `R-DISC-01 exact OJK/LPS disclaimer text (ID and EN)`, `R-PHOTO-03 no alcohol, gambling, or luxury flexing`. Rule ids make citations and rubric mapping trivial.
- Bilingual content: automatic per-language analyzers do not cover Bahasa Indonesia, so rely on **vector + semantic** matching and write rules in both EN and ID.
- Leave image verbalization **on** so logo and color-swatch pages become searchable text.

**KB config:** extractive output, `low` default, `retrieveDefaults` 30 s / 8 docs / 6,000 tokens, retrieval instructions that prefer exact rules.

**Query patterns:**

| Caller | When | Query (messages) | Effort | Use of result |
|---|---|---|---|---|
| Brand Knowledge step | Once per run, after Brief | "Brand rules for {product_line} {channel} {occasion} campaign aimed at {audience}: logo placement and clear space, palette hex, typography, photography do and don't, mandatory disclaimers (ID and EN), tone of voice." | `low` | Build a `BrandContext` object (rules list with `ref_id`), store in workflow state, cache by `(product_line, channel, occasion)` |
| Art Director | Each generation attempt | No new retrieval on attempt 1: use `BrandContext`. On refine: targeted retrieve for each failed criterion, for example "Exact rule for logo clear space and allowed backgrounds" | `minimal` | Convert rules into prompt constraints ("leave bottom 12% clear", palette list) |
| Brand Guardian | Each critique | Uses `BrandContext` as rubric source; one extra retrieve only when a criterion lacks a rule: "Rules about {criterion} for {channel}" | `minimal` or `low` | Cite `ref_id` per criterion in the JSON verdict |
| Copywriter | Once | "Tone of voice, forbidden words, mandatory disclaimer text in Bahasa Indonesia and English" | `low` | Exact disclaimer strings, never paraphrased |

Why direct retrieve instead of letting each agent call the MCP tool: predictable latency inside a 3-loop critique cycle, one retrieval to cache, full `references` for the UI, and no dependency on the model deciding to call the tool. Keep Path 2 (Foundry prompt agent with the KB MCP tool) for the demo and as a "Ask the brand book" chat panel.

Sketch of the direct call (`2026-08-01-preview` SDK):

```python
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    KnowledgeBaseRetrievalRequest, KnowledgeBaseMessage, KnowledgeBaseMessageTextContent,
    KnowledgeRetrievalMinimalReasoningEffort)

kb = KnowledgeBaseRetrievalClient(SEARCH_ENDPOINT, cred, knowledge_base_name="jagarupa-brandbook-kb")
res = kb.retrieve(KnowledgeBaseRetrievalRequest(
    messages=[KnowledgeBaseMessage(role="user", content=[KnowledgeBaseMessageTextContent(text=q)])],
    retrieval_reasoning_effort=KnowledgeRetrievalMinimalReasoningEffort()))
chunks = json.loads(res.response[0].content[0].text)   # [{"ref_id": "0", "title": ..., "content": ...}]
```

In FastAPI use the async variant `azure.search.documents.knowledgebases.aio.KnowledgeBaseRetrievalClient` (present in `12.1.0b2`) with `azure.identity.aio.DefaultAzureCredential`.

## Decisions and open questions

Decisions (proposed):
- Use **Foundry IQ KB over Blob** for brand rules; use the direct Search index (doc 14) for past assets.
- **Extractive** output, **`low`** default, `minimal` for targeted refine lookups; no answer synthesis.
- Workflow calls **retrieve** directly and caches `BrandContext`; a Foundry prompt agent with the KB MCP tool exists for the demo and chat panel.
- Add `brand-rules.md` with rule ids next to the PDF.
- Search service: Basic tier, Southeast Asia (or same region as the Foundry resource if image model availability forces it).

Open questions:
- Which region hosts the image model (`gpt-image-1` is limited access; see doc 14)? This drives the Foundry and Search region choice.
- Does the brand book contain logo artwork we want returned as images? If yes, test **image serving (preview)** vs just storing logo PNGs separately (simpler; recommended).
- Is the hackathon subscription allowed to create ARM `RemoteTool` connections (needs Foundry Project Manager + role assignment rights)?
- Pin `azure-search-documents==12.1.0b2` (preview) or accept GA `12.0.0` with minimal extractive only? Recommendation: preview, because `low` planning is the Foundry IQ story.

## Risks

- **Preview churn:** planning, reasoning effort, MCP connection and `retrieveDefaults` are preview; API versions changed three times in 2026 (`2026-04-01`, `2026-05-01-preview`, `2026-08-01-preview`). Pin versions in code and `.env`.
- **Region mismatch:** Indonesia Central lacks agentic retrieval and semantic ranker; some US/EU regions are "high demand" and block new Search services (East US, East US 2, West US, West US 3, North Europe, Germany West Central per the regions page).
- **RBAC delays:** role assignments can take minutes to propagate; 403s from Search or ARM are the most common first-hour failure.
- **Ingestion failures:** image verbalization on a large, image-heavy PDF is slow and costs tokens; check `itemsUpdatesFailed` before demoing.
- **Tool not called:** if agents use Path 2, weak instructions lead to answers from model memory. Mitigated by direct retrieval in the workflow.
- **Bilingual recall:** no Indonesian language analyzer; keyword leg weaker for ID queries. Mitigate with bilingual rule text and hybrid search.
- **Indirect prompt injection:** retrieved chunks are untrusted input; the brand book is ours, but never let retrieved text alter tool permissions (see doc 15).

## Sources

- What is Foundry IQ: https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq
- Foundry IQ FAQ: https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq
- Connect a Foundry IQ KB to Foundry Agent Service: https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect
- Agentic retrieval overview (availability, billing): https://learn.microsoft.com/azure/search/agentic-retrieval-overview
- Knowledge source overview: https://learn.microsoft.com/azure/search/agentic-knowledge-source-overview
- Blob knowledge source: https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-blob
- Create a knowledge base (supported models): https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base
- Retrieval reasoning effort: https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-set-retrieval-reasoning-effort
- Retrieve action and MCP endpoint: https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve
- Migrate agentic retrieval code: https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-migrate
- Service limits (agentic retrieval): https://learn.microsoft.com/azure/search/search-limits-quotas-capacity#agentic-retrieval-limits
- Region support: https://learn.microsoft.com/azure/search/search-region-support
- Agent Framework Azure AI Search package: https://github.com/microsoft/agent-framework/tree/main/python/packages/azure-ai-search
- End-to-end sample: https://github.com/Azure-Samples/azure-search-python-samples/tree/main/agentic-retrieval-pipeline-example

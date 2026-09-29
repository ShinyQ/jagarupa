# 14. Multimodal RAG for JagaRupa (image + text retrieval on Azure)

> Scope: how JagaRupa retrieves past approved campaign images for (a) "show similar past campaigns" and (b) style references fed to the image model. Researched 2026-09-29 against Microsoft Learn. Everything marked **PREVIEW**, **REGION-LIMITED**, or **ACCESS APPROVAL** needs a check on day 0.

## TL;DR

- Azure AI Search supports two multimodal paths: **image verbalization** (LLM writes a caption, then text embeddings) and **direct multimodal embeddings** (image and text in one vector space). Only the second supports **query-by-image** through a vectorizer. ([overview](https://learn.microsoft.com/azure/search/multimodal-search-overview))
- The direct-embedding options on Search are all **PREVIEW**: Azure Vision multimodal embeddings skill/vectorizer, and the Foundry model catalog (Cohere Embed v3/v4) vectorizer. Azure Vision Image Analysis (the API behind Vision embeddings) **retires 2028-09-25**, and Microsoft points to **Cohere Embed v4** as the replacement for image embeddings. ([migration](https://learn.microsoft.com/azure/ai-services/computer-vision/migration-options))
- **Recommendation for a 2-day solo build:** a small **push-mode index** (Python SDK, no indexer or skillset) with **GA-only core**: GPT vision verbalization + `text-embedding-3-large` + hybrid + semantic ranker. Add an **optional image vector** (Cohere Embed v4 computed in app code, pushed as raw vectors) for "more like this image". Query-by-uploaded-image falls back to "verbalize the query image, then text search" if the image vector is not ready.
- Retrieved images feed the generator through the **Images Edit API**, which accepts multiple input images (current docs: up to 16).
- **Blocker to verify now:** `gpt-image-1` is **limited access preview (registration required)**. `gpt-image-2` is GA. Plan for `gpt-image-2` unless approval for `gpt-image-1` is already in hand. ([image models](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e))

## Status flags (as of 2026-09-29)

| Capability | Status | Notes |
|---|---|---|
| Vector fields, HNSW, hybrid search | GA | All regions, all tiers, no extra charge ([vector search](https://learn.microsoft.com/azure/search/vector-search-overview)) |
| Semantic ranker | GA, **REGION-LIMITED** | Free plan with monthly allowance, then pay-as-you-go ([semantic ranking](https://learn.microsoft.com/azure/search/semantic-search-overview)) |
| GenAI Prompt skill (image verbalization) | GA in REST `2026-04-01` | Chat Completions endpoints only, not `/openai/responses` ([skill](https://learn.microsoft.com/azure/search/cognitive-search-skill-genai-prompt)) |
| Azure Vision multimodal embeddings skill + vectorizer | **PREVIEW**, **REGION-LIMITED** | Search, Foundry resource, and Vision must share a supported region for key-based billing ([skill](https://learn.microsoft.com/azure/search/cognitive-search-skill-vision-vectorize)) |
| Foundry model catalog vectorizer (Cohere Embed v3/v4) via AML skill | **PREVIEW** | **Serverless deployments only**, and they must be created with Azure CLI, not the portal ([catalog vectorizer](https://learn.microsoft.com/azure/search/vector-search-vectorizer-azure-machine-learning-ai-studio-catalog), [integrated vectorization with catalog](https://learn.microsoft.com/azure/search/vector-search-integrated-vectorization-ai-studio)) |
| `imageUrl` / `imageBinary` vector queries | Needs an image-capable vectorizer (preview ones above) | Cohere catalog vectorizer supports `text` and `imageBinary`, **not** `imageUrl` |
| "Import data" wizard, Multimodal RAG tile | Portal feature, creates index on the **latest preview REST API** | Built for documents with embedded images (PDFs), sources: Blob or ADLS Gen2 ([quickstart](https://learn.microsoft.com/azure/search/search-get-started-portal-image-search)) |
| Foundry IQ knowledge bases / agentic retrieval | Mixed GA + **PREVIEW** | Portals expose preview-only access; some features GA in `2026-04-01` ([What is Foundry IQ](https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq)) |
| Foundry IQ image serving (`assetStore`) | **PREVIEW** | Surfaces document-embedded images in answers ([blob KS](https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-blob)) |
| `gpt-image-1` / `gpt-image-1.5` / `gpt-image-1-mini` | **LIMITED ACCESS PREVIEW, ACCESS APPROVAL** | Apply at aka.ms/oai/gptimage1access |
| `gpt-image-2` (and 2.5 variants) | GA | Recommended fallback |
| Azure Vision Image Analysis 4.0 | Deprecated, **retires 2028-09-25** | Fine for a hackathon, bad for a roadmap slide |

## Building blocks

### Two ways to make images searchable

| | Image verbalization + text embeddings | Direct multimodal embeddings |
|---|---|---|
| How | GenAI Prompt skill (or your own GPT call) writes a description per image; the text is embedded with Azure OpenAI / Foundry / Vision | Image pixels and text go into one shared vector space (Azure Vision multimodal 4.0 or Cohere Embed v3/v4) |
| Strengths | Captions are human readable, citable, filterable, and work with keyword + semantic ranker. Captures brand-relevant concepts (tone, layout, "logo top-left") | Captures visual similarity (palette, composition) that captions miss. Enables query-by-image |
| Weaknesses | One LLM call per image at ingestion. **No image-to-vector queries** | Vectors are opaque. Preview-only on Search. Region coupling (Vision) |

Source: [Multimodal search overview, options for embedding and querying](https://learn.microsoft.com/azure/search/multimodal-search-overview#options-for-multimodal-content-embedding).

### Skills and pipeline pieces (indexer path)

- **Extraction:** Document Extraction skill (default) or Document Layout skill / Azure Content Understanding skill (enhanced, needs a Foundry resource in a supported region). Layout has built-in chunking. ([tutorial](https://learn.microsoft.com/azure/search/tutorial-multimodal))
- **Chunking:** Text Split skill.
- **Verbalization:** GenAI Prompt skill with a vision chat model (gpt-4o, gpt-4o-mini, gpt-5, gpt-5-mini, gpt-5-nano, phi-4 listed for the wizard).
- **Embedding:** Azure OpenAI Embedding skill (`text-embedding-3-small/large`, `ada-002`), AML skill (Cohere from Foundry catalog), or Azure Vision multimodal embeddings skill.
- **Shaper skill** adds metadata such as page numbers; knowledge store can hold cropped images.
- **Integrated vectorization:** the same model is attached as a **vectorizer** on the index so text (or image) queries are embedded at query time. Skill and vectorizer must point to the same model. ([configure a vectorizer](https://learn.microsoft.com/azure/search/vector-search-how-to-configure-vectorizer))

| Vectorizer | Models | Status |
|---|---|---|
| Azure OpenAI | text-embedding-ada-002, 3-small, 3-large | GA |
| Foundry model catalog | Cohere-embed-v3-english, v3-multilingual, Cohere-embed-v4 | PREVIEW |
| Azure Vision | Multimodal embeddings 4.0 API | PREVIEW |

### The "Import and vectorize data" multimodal wizard

- Portal: Search service, **Import data**, source Blob/ADLS Gen2, tile **Multimodal RAG**, then choose **Image Verbalization** (LLM + embedding model) or **Multimodal Embedding** (Foundry Cohere or Azure Vision).
- Generates data source, skillset, index (preview API schema), and indexer. You cannot edit the index during the wizard.
- Requires **Basic tier or higher** for managed identity. Search and the multi-service account must be in the **same region** for the Vision option.
- Fit for JagaRupa: good for the **brand book PDF** (text + embedded logo/palette pages). Weak fit for the **asset library**, because our records are single images with rich business metadata (campaign, channel, approval) that the wizard schema does not model.

### Query side

- **Hybrid query:** keyword (BM25) + one or more vector queries in one request, merged with RRF, then optional **semantic ranker** rerank. ([hybrid](https://learn.microsoft.com/azure/search/hybrid-search-overview))
- **Vector query kinds:** `vector` (raw floats, GA), `text` (needs vectorizer, GA with AOAI), `imageUrl` / `imageBinary` (needs image vectorizer, preview). ([vector query](https://learn.microsoft.com/azure/search/vector-search-how-to-query))
- **Filters** on vector queries (pre-filter) for `product_line`, `channel`, `approval_status`.
- Search Explorer "Image view" lets you drag and drop an image as a query when an image vectorizer is configured: nice for a live demo, only on the preview paths.

### Region notes for an Indonesian bank story

From the [Search region list](https://learn.microsoft.com/azure/search/search-region-support) and [Vision regions](https://learn.microsoft.com/azure/ai-services/computer-vision/overview-image-analysis#region-availability):

| Region | AI enrichment | Semantic ranker | Agentic retrieval | Vision multimodal embeddings |
|---|---|---|---|---|
| Indonesia Central | no | no | no | not listed |
| Southeast Asia | yes | yes | yes | yes |
| Sweden Central / East US | yes | yes | yes | yes |

- Data residency story: Southeast Asia is the closest region with the full feature set. Image model availability is a separate table; `gpt-image-*` may force a different region for the Azure OpenAI resource. Keyless (managed identity) connections avoid the "same region" billing constraint for skills.

## Approach comparison

| | A. Verbalize + text vectors (GA core) | B. Azure Vision multimodal (integrated) | C. Cohere Embed v4 (Foundry) |
|---|---|---|---|
| Retrieval quality for "similar campaigns" by brief text | High (captions carry brand semantics; semantic ranker helps) | Medium (CLIP-style, weaker on abstract brand tone) | High (multilingual incl. text + image, interleaved inputs) |
| Visual similarity (palette, layout) | Medium (only what the caption says) | High | High |
| Query by uploaded image | Only via "verbalize the query image" workaround | Yes, `imageUrl` + `imageBinary` | Yes via `imageBinary` if using the catalog vectorizer; or app-side embedding + raw `vector` query |
| Bahasa Indonesia text queries | Good (`text-embedding-3-large` is multilingual) | Multilingual model `2023-04-15` supports 102 languages | Model card lists en, fr, es, it, de, pt-br, ja, ko, zh-cn, ar; **Indonesian not listed**, test it |
| Build effort (solo, 2 days) | Low: ~40 lines of Python, push API | Low in wizard, medium by code; region fiddling | Medium: CLI serverless deployment for the vectorizer path, or app-side call + raw vectors |
| Cost for ~50 to 200 images | One vision LLM call + one embedding per image; negligible | Vision per-transaction; negligible | Per-token embedding; negligible |
| Region availability | Broad | **Limited** list; must co-locate | Check Foundry region table for `embed-v-4-0`; serverless availability varies |
| Preview status | **All GA** (except you may choose preview API for extras) | **Preview** skill + vectorizer; underlying API deprecated | **Preview** vectorizer; model itself deployable |
| Longevity | Good | Poor (retires 2028-09-25) | Good (Microsoft's stated replacement) |

### Recommendation: A as the core, C as an optional second vector, pushed from app code

Why:
1. The demo-critical path ("show similar past campaigns for this brief", "pick 3 style references") is text-driven and works fully on GA features.
2. Pushing documents from Python avoids indexer/skillset debugging, which is the top time sink for a solo builder.
3. Computing Cohere Embed v4 image vectors **in app code** and pushing them as raw vectors avoids the preview catalog vectorizer and its CLI-only serverless deployment. "More like this asset" then uses a `kind: vector` query with the stored vector of the clicked asset (GA query path, no vectorizer needed).
4. If Cohere is not deployable in time, the image vector field stays empty and the UI hides "visual similarity". Nothing else breaks.

Use the **wizard** (or a Foundry IQ blob knowledge source) only for the **brand book PDF**, which is covered in the Brand Knowledge doc.

## Index schema proposal: `jagarupa-assets`

One document per approved image (human-approved legacy assets and JagaRupa outputs that passed Guardian **and** a human approve click).

| Field | Type | Attributes | Purpose |
|---|---|---|---|
| `id` | Edm.String | key | Asset id |
| `campaign_id` | Edm.String | filterable, facetable | Group variants of one campaign |
| `title` | Edm.String | searchable | Short name, e.g. "Ramadan Tabungan 2025 IG feed" |
| `caption_en` | Edm.String | searchable (en.microsoft) | GPT verbalization, English |
| `caption_id` | Edm.String | searchable (id.microsoft) | GPT verbalization, Bahasa Indonesia |
| `headline_text` | Edm.String | searchable | On-image copy (OCR by the same GPT call) |
| `product_line` | Edm.String | filterable, facetable | savings, credit_card, mortgage_kpr, sme_loan, digital_app |
| `channel` | Edm.String | filterable, facetable | ig_feed, ig_story, web_banner, billboard, email |
| `aspect_ratio` | Edm.String | filterable | 1:1, 4:5, 9:16, 16:9 |
| `occasion` | Edm.String | filterable, facetable | ramadan, lebaran, imlek, hut_ri, year_end, none |
| `audience` | Collection(Edm.String) | filterable | gen_z, young_family, sme_owner, affluent |
| `tone_tags` | Collection(Edm.String) | searchable, filterable, facetable | warm, trustworthy, celebratory, minimal |
| `palette_hex` | Collection(Edm.String) | filterable | Dominant colors, e.g. `#0B3D91` |
| `palette_compliant` | Edm.Boolean | filterable | Palette within brand tolerance |
| `logo_position` | Edm.String | filterable | top_left, top_right, bottom_right, none |
| `has_disclaimer` | Edm.Boolean | filterable | OJK/LPS disclaimer present |
| `brand_score` | Edm.Double | filterable, sortable | Guardian weighted score 0 to 1 |
| `rubric_json` | Edm.String | retrievable only | Full Guardian verdict for explainability |
| `source` | Edm.String | filterable | legacy_approved, jagarupa_generated |
| `approval_status` | Edm.String | filterable | approved, rejected, pending (only `approved` is used for references) |
| `approved_at` | Edm.DateTimeOffset | filterable, sortable | Recency boosts |
| `image_url` | Edm.String | retrievable | Blob URL (private; app issues short-lived SAS or proxies) |
| `thumb_url` | Edm.String | retrievable | 512 px thumbnail for the UI |
| `text_vector` | Collection(Edm.Single) | 3072 dims (`text-embedding-3-large`), HNSW, cosine, AOAI vectorizer | Embedding of `title + caption_en + caption_id + tone_tags` |
| `image_vector` | Collection(Edm.Single) | 1024 dims (Cohere Embed v4 supports 256/512/1024/1536), HNSW, cosine, **no vectorizer** | Optional pixel-level similarity |

Index config:
- `vectorSearch`: one HNSW algorithm, two profiles (`text-profile` with AOAI vectorizer, `image-profile` without).
- `semantic`: `titleField=title`, `contentFields=[caption_en, caption_id, headline_text]`, `keywordsFields=[tone_tags]`.
- Consider `stored: false` on vector fields to cut storage (they are not needed in results; retrieve them via a separate lookup for "more like this" or keep `image_vector` retrievable only if small).

## Ingestion flow

```
Blob container "approved-assets/"         (PNG/JPG + sidecar JSON with campaign/channel/approval)
        |
        v
ingest.py (runs locally or as a Container Apps job)
  1. read image + sidecar metadata
  2. GPT vision (gpt-5-mini or gpt-4.1) with structured output (JSON schema):
       caption_en, caption_id, headline_text, tone_tags, palette_hex, logo_position,
       has_disclaimer, occasion guess
  3. text-embedding-3-large(title + captions + tags)        -> text_vector
  4. [optional] Cohere embed-v4(image, input_type=image)    -> image_vector
  5. make 512px thumbnail -> blob
  6. SearchClient.merge_or_upload_documents(batch)
        |
        v
Azure AI Search index "jagarupa-assets"
```

Notes:
- Use the **Brand Guardian's own vision prompt** for step 2 so palette and logo fields are computed the same way at ingestion and at critique time.
- Feedback loop: when a user approves a JagaRupa output, call the same function with `source=jagarupa_generated`. The library grows during the demo, which is a nice story.
- Seed set: 30 to 60 synthetic "past campaigns" generated once with the image model and hand-curated. Keep the sidecar JSON in the repo for reproducibility.

Illustrative push snippet:

```python
from azure.search.documents import SearchClient
from azure.identity import DefaultAzureCredential

search = SearchClient(endpoint, "jagarupa-assets", DefaultAzureCredential())
search.merge_or_upload_documents([{
    "id": asset_id,
    "title": meta["title"],
    "caption_en": v["caption_en"], "caption_id": v["caption_id"],
    "product_line": meta["product_line"], "channel": meta["channel"],
    "tone_tags": v["tone_tags"], "palette_hex": v["palette_hex"],
    "approval_status": "approved", "brand_score": meta.get("brand_score", 1.0),
    "image_url": blob_url, "thumb_url": thumb_url,
    "text_vector": text_vec, "image_vector": img_vec,  # img_vec may be omitted
}])
```

## Query flows

### Q1. "Show similar past campaigns" for a brief (primary)

```python
from azure.search.documents.models import VectorizableTextQuery

results = search.search(
    search_text=brief.summary,                       # keyword leg
    vector_queries=[VectorizableTextQuery(
        text=brief.summary, k_nearest_neighbors=20, fields="text_vector")],
    filter="approval_status eq 'approved' and product_line eq 'savings'",
    query_type="semantic", semantic_configuration_name="brand-sem",
    select=["id", "title", "thumb_url", "image_url", "tone_tags", "brand_score"],
    top=6,
)
```

Optional: `scoringProfile` boost on `approved_at` freshness and `brand_score`.

### Q2. "More like this asset" (visual)

Look up the clicked asset's `image_vector` and send it as a raw `VectorizedQuery` on `image_vector` (GA query kind). Filter out the same `campaign_id` to avoid near-duplicates.

### Q3. Query by uploaded image (mood board)

- If `image_vector` exists: embed the upload with Cohere Embed v4 in app code, then raw vector query (no preview vectorizer needed).
- Else: send the upload to the GPT vision verbalizer, then run Q1 with the resulting caption. Slower (one extra LLM call) but GA-only.

### Q4. Agent tool

Expose Q1 to the Art Director agent as a function tool `find_style_references(brief_summary, product_line, channel, k=3)` returning ids, thumbnails, captions, and why each was chosen. Log the tool call (see doc 16).

## Feeding retrieved images to the image model as references

- The **Images Edit** endpoint (`POST .../openai/deployments/<deployment>/images/edits`, or the v1 path) accepts input images as multipart form data. Current docs: **up to 16 input images**, each PNG/JPG under 50 MB. The endpoint is documented as GA; the **model** access (gpt-image-1 limited access vs gpt-image-2 GA) is the gating item. ([image edit API](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#call-the-image-edit-api))
- Recommended reference bundle per generation (keep it small for latency and cost):
  1. Official logo PNG (transparent) from the brand book.
  2. Top 2 style references from Q1 (thumbnails upscaled to 1024 are enough).
  3. On refine loops: the previous attempt plus Guardian's corrective instructions.
- Prompt pattern: "Image 1 is the logo: reproduce it exactly in the {logo_zone}. Images 2 and 3 are style references: match palette, lighting, and composition rhythm, do not copy their people, text, or layout literally. Leave the bottom 12% clear for the disclaimer (added by Composer)."
- Let **Composer** render the final headline, disclaimer, and logo overlay deterministically (Pillow) when accuracy matters. The model's text rendering is good but a legal disclaimer must be exact.

```python
from openai import AzureOpenAI  # or OpenAI(base_url=".../openai/v1/")
client = AzureOpenAI(azure_endpoint=aoai_endpoint, azure_ad_token_provider=token_provider,
                     api_version=API_VERSION)
resp = client.images.edit(
    model="gpt-image-2",                       # or approved gpt-image-1 deployment
    image=[open("logo.png", "rb"), open(ref1, "rb"), open(ref2, "rb")],
    prompt=art_director_prompt,
    size="1024x1024",
)
png_b64 = resp.data[0].b64_json               # GPT-image models always return base64
```

- Record in the trace which asset ids were used as references (`jagarupa.refs.ids`). This gives provenance for the judges and for later "which references lead to first-pass compliance" analysis.

## How this relates to Foundry IQ

- Foundry IQ = a **knowledge base** (agentic retrieval engine) over **knowledge sources**, running on Azure AI Search. Agents in Foundry Agent Service or **Microsoft Agent Framework** can call it; so can any app via REST/SDK. ([What is Foundry IQ](https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq))
- Relevant knowledge source types:
  - **Blob knowledge source** (indexed): generates index + indexer + skillset from a container. Supports `chatCompletionModel` for **image verbalization** (`disableImageVerbalization: false`), `embeddingModel`, and `contentExtractionMode` `minimal` or `standard` (standard needs Content Understanding region). Image serving via `assetStore` is **PREVIEW**. Best fit for the **brand book PDF**.
  - **Search index knowledge source**: wraps an **existing** index (like `jagarupa-assets`) if it meets agentic retrieval requirements (semantic config, etc.). ([index requirements](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-index))
- Query planning LLMs: gpt-4o, gpt-4.1, gpt-5 series only; `minimal` reasoning effort works without an LLM. ([FAQ](https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq))
- Recommended split:
  - Brand Knowledge agent: Foundry IQ knowledge base over the brand book (text rules, palette, logo zones, forbidden content, disclaimer wording). This is where the hackathon's "Foundry IQ" box gets ticked.
  - Asset retrieval: direct `SearchClient` calls (Q1 to Q3) because we need deterministic filters, raw image vectors, and URLs back, which agentic retrieval does not expose as cleanly.
  - Stretch: also register `jagarupa-assets` as a search index knowledge source so the Brief agent can answer "what did we run last Ramadan?" in natural language.

## Sources

- Multimodal search overview: https://learn.microsoft.com/azure/search/multimodal-search-overview
- Quickstart, multimodal search in the portal (wizard): https://learn.microsoft.com/azure/search/search-get-started-portal-image-search
- Tutorial, multimodal with Document Layout skill: https://learn.microsoft.com/azure/search/tutorial-multimodal
- GenAI Prompt skill: https://learn.microsoft.com/azure/search/cognitive-search-skill-genai-prompt
- Azure Vision multimodal embeddings skill (preview): https://learn.microsoft.com/azure/search/cognitive-search-skill-vision-vectorize
- Azure Vision vectorizer (preview): https://learn.microsoft.com/azure/search/vector-search-vectorizer-ai-services-vision
- Foundry model catalog vectorizer (preview): https://learn.microsoft.com/azure/search/vector-search-vectorizer-azure-machine-learning-ai-studio-catalog
- Integrated vectorization with Foundry catalog models (preview): https://learn.microsoft.com/azure/search/vector-search-integrated-vectorization-ai-studio
- Configure a vectorizer: https://learn.microsoft.com/azure/search/vector-search-how-to-configure-vectorizer
- Create a vector query: https://learn.microsoft.com/azure/search/vector-search-how-to-query
- Hybrid search: https://learn.microsoft.com/azure/search/hybrid-search-overview
- Semantic ranking: https://learn.microsoft.com/azure/search/semantic-search-overview
- Search regions: https://learn.microsoft.com/azure/search/search-region-support
- Azure Vision Image Analysis overview and regions: https://learn.microsoft.com/azure/ai-services/computer-vision/overview-image-analysis
- Image Analysis retirement and migration (Cohere Embed v4 recommended): https://learn.microsoft.com/azure/ai-services/computer-vision/migration-options
- Cohere models sold by Azure (embed-v-4-0): https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure
- What is Foundry IQ: https://learn.microsoft.com/azure/foundry/agents/concepts/what-is-foundry-iq
- Foundry IQ FAQ: https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq
- Blob knowledge source: https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-blob
- Search index knowledge source: https://learn.microsoft.com/azure/search/agentic-knowledge-source-how-to-search-index
- Index for agentic retrieval: https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-index
- Azure OpenAI image generation and edit (models table, access, edit API): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- Vector samples repo: https://github.com/Azure/azure-search-vector-samples

## Decisions and open questions

Decisions (proposed):
1. Push-mode index built from Python, no indexer or skillset for assets.
2. Core retrieval = GPT verbalization + `text-embedding-3-large` + hybrid + semantic ranker (GA only).
3. Optional `image_vector` from Cohere Embed v4 computed app-side; raw vector queries only.
4. Brand book goes through Foundry IQ (blob knowledge source or wizard), not the asset index.
5. Image model = `gpt-image-2` by default; switch to `gpt-image-1` only if access is already approved.
6. Region: Search + Foundry project in **Southeast Asia** if all models are available there; otherwise Sweden Central / East US 2 for everything, with a residency caveat on the slide.

Open questions:
1. Is `gpt-image-1` access already granted on the hackathon subscription? If not, is `gpt-image-2` deployable in the chosen region?
2. Is `embed-v-4-0` deployable (Global Standard or serverless) in the chosen region, and how well does it handle Bahasa Indonesia text (not in its listed languages)?
3. Does the hackathon provide a Search service tier with semantic ranker (Basic+)? Free tier lacks managed identity.
4. Do we need query-by-uploaded-image in the demo, or is "more like this asset" enough?
5. Exact Images Edit limits and fidelity options for the deployed model version (docs changed across gpt-image versions; confirm on the model page).

## Risks

- **Access approval (high):** `gpt-image-1` limited access can block the whole generation path. Mitigation: plan on GA `gpt-image-2`.
- **Preview drift (medium):** Vision and catalog vectorizers, wizard index schema (preview API), Foundry IQ portal features can change or be region-gated. Mitigation: GA-only core path.
- **Region mismatch (medium):** Indonesia Central lacks AI enrichment and semantic ranker; Vision embeddings need co-location. Mitigation: pick one full-feature region on day 0 and verify every deployment before coding.
- **Deprecation (low for hackathon, high for roadmap):** Azure Vision Image Analysis retires 2028-09-25.
- **Caption bias (medium):** retrieval quality depends on the verbalization prompt; poor captions give poor references. Mitigation: reuse the Guardian's structured prompt; spot-check 10 captions.
- **Reference leakage (medium):** the image model may copy faces, text, or layouts from references. Mitigation: prompt constraints, limit to 2 references, Guardian "originality" check, and only use synthetic seed assets (no real people or third-party IP).
- **Latency (low to medium):** each extra reference image adds upload and processing time; image calls already take 10 to 30 s. Mitigation: thumbnails, cap references at 3.
- **Blob access (low):** private image URLs must be served via SAS or proxy; do not make the container public.

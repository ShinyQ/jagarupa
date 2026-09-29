# 13. Guardrails and safety for JagaRupa

> Scope: which Microsoft safety controls protect each step of the JagaRupa flow (brief, retrieval, MCP tool, image generation, critic, copy, compose), what we add in code for brand rules, and how the UI degrades gracefully when something is blocked. Researched 2026-09-29 against Microsoft Learn. Flags: **PREVIEW**, **REGION-LIMITED**, **ACCESS APPROVAL**, **RETIRING**.

## TL;DR

- Foundry **guardrails** (the new name for content filters) are named sets of **controls**: risk + intervention point + action. Intervention points: **user input**, **tool call (PREVIEW, agents only)**, **tool response (PREVIEW, agents only)**, **output**. ([overview](https://learn.microsoft.com/azure/foundry/guardrails/guardrails-overview))
- **Big architectural catch:** agent-level guardrails (including scanning **tool responses** for indirect prompt injection) apply **only to agents running in Foundry Agent Service**. Our Agent Framework agents run inside FastAPI and call model deployments directly, so they only get the **model deployment's guardrail** (user input + output). Tool/MCP outputs must be checked **in our code**, via Agent Framework **function middleware** calling the Content Safety **Prompt Shields** API.
- Image models always run input + output moderation. Blocks come back as `contentFilter` / `content_policy_violation`. **Photorealistic minors are blocked by default.** ([image RAI](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#responsible-ai-and-image-generation))
- Azure AI Content Safety **Analyze Image** (GA, `2024-09-01`) gives Hate/Sexual/Violence/Self-harm severities 0/2/4/6 for uploaded references and composed outputs. Max 4 MB, 50-7200 px.
- **Custom categories (standard) was scheduled to retire 2026-09-01** (now past). **Custom categories (rapid)** is **PREVIEW** and supports **images**, a good fit for "competitor logo" incidents.
- **Bahasa Indonesia is not a trained language** for Content Safety harm models, and Prompt Shields / groundedness / protected material were tested in **English only**. Run checks on the English copy too, and add Indonesian blocklists.
- Brand rules (competitor logos, real people, palette, mandatory OJK/LPS disclaimers, forbidden claims) are **our code**: deterministic checks in Python plus the GPT vision Brand Guardian rubric.

## Status flags (as of 2026-09-29)

| Control | Status | Where | Notes |
|---|---|---|---|
| Harm categories (hate, sexual, violence, self-harm) | GA | Models, agents | Thresholds per category and direction |
| Prompt Shields: user prompt attacks (jailbreak) | GA | Models, agents | User input point |
| Prompt Shields: indirect attacks (documents) | GA for models; agent tool-response point **PREVIEW** | Models (with document delimiters), agents | Needs documents marked up in the prompt |
| Spotlighting | **PREVIEW** | Models only | Not for agents |
| Protected material (text, code) | GA | Models, agents | English-tested; min 110 chars on completions |
| Groundedness detection | **PREVIEW**, **REGION-LIMITED** | Models only (not agents) | Sweden Central, UK South, East US, East US 2, Canada East, West US |
| PII detection | **PREVIEW** | Models, agents | |
| Task adherence | **PREVIEW** | Models, agents | Global / US / EU data zone only |
| Agent guardrails (any) | **PREVIEW** | Foundry Agent Service agents only | Not our in-process MAF agents |
| Turning filters off / below defaults | **ACCESS APPROVAL** (modified guardrails form) | | Not needed |
| Content Safety Analyze Image | GA | Standalone API | |
| Analyze multimodal (image + text) | **PREVIEW** | Standalone API | Text max 1K chars |
| Custom categories (standard) | **RETIRING 2026-09-01** (past) | | Do not use |
| Custom categories (rapid), text + image | **PREVIEW**, **REGION-LIMITED** | Standalone API | Up to 1,000 samples per incident |
| Photoreal minors in image gen | Blocked by default; **ACCESS APPROVAL** to unblock | Image models | Enterprise tier auto-approved |

## 1. Foundry guardrails (platform layer)

### How they are built

- A guardrail = collection of controls. Each control = **risk** (for example Violence, User prompt attack) + **intervention point** + **action** (`Annotate` for models only, or `Annotate and block`). ([overview](https://learn.microsoft.com/azure/foundry/guardrails/guardrails-overview), [configure](https://learn.microsoft.com/azure/foundry/guardrails/how-to-create-guardrails))
- Default for every model deployment: **`Microsoft.DefaultV2`**. An agent inherits its model deployment's guardrail unless you assign one; an assigned agent guardrail **fully overrides** the model's.
- Severity thresholds for harm categories: Off (approval only), Low, Medium, High. Practical meaning (classic content-filter docs): threshold **Low** blocks low + medium + high (strictest), **High** blocks only high (most lenient). The new overview page's wording on "restrictive" reads the other way; **test with a known sample** before the demo.
- Guardrails moderate only the **first 1,000 characters** of text in Foundry. ([limits](https://learn.microsoft.com/azure/ai-services/content-safety/region-availability#service-limits))

### Our guardrail config (proposal)

Create one custom guardrail `jr-guardrail` and assign it to every JagaRupa deployment (chat, vision critic, image model):

| Risk | User input | Output | Why |
|---|---|---|---|
| Hate, Sexual, Self-harm | block at Low | block at Low | Bank brand, zero tolerance |
| Violence | block at Medium | block at Medium | Avoid false positives on "protect your family" style copy |
| User prompt attacks | block | n/a | Brief text is user-controlled |
| Indirect attacks | block (on `<documents>` content) | n/a | Retrieved brand-book chunks, MCP output |
| Protected material (text) | n/a | annotate + block | Copywriter must not reproduce lyrics/slogans of others |
| PII (**PREVIEW**) | annotate | annotate | Do not put customer data in campaigns |
| Blocklist `jr-id-terms` | block | block | Indonesian slurs, competitor bank names, forbidden claims |

### Indirect prompt injection for model calls

For Chat Completions / Responses, the safety system scans the **latest user message** for harms and jailbreak. To have **indirect attack** and **groundedness** checks run on retrieved or tool content, wrap it in the document delimiter ([document embedding](https://learn.microsoft.com/azure/foundry/guardrails/how-to-create-guardrails#document-embedding-in-prompts)):

```text
""" <documents> {brand_book_chunks_or_mcp_output} </documents> """
```

Annotations come back as `prompt_filter_results[].content_filter_results.indirect_attack|jailbreak { detected, filtered }`. ([Prompt Shields](https://learn.microsoft.com/azure/foundry/openai/concepts/content-filter-prompt-shields))

## 2. Code-level guardrails for Agent Framework and MCP

Because our agents are Microsoft Agent Framework (MAF) agents in FastAPI, not Foundry-hosted, we add our own intervention points with MAF middleware ([middleware](https://learn.microsoft.com/agent-framework/concepts/agents/middleware/)):

- **Agent middleware**: before/after each agent run (Brief, Copywriter). Run Prompt Shields on user brief; run text moderation + blocklist + regex rules on outputs.
- **Function middleware**: wraps every tool call, **including MCP tools**. After the tool returns, send its output to Prompt Shields as a `document`. If `attackDetected`, drop the payload and return a policy error string to the model so the loop continues.
- **Chat middleware**: last chance to add `<documents>` delimiters around tool content before it reaches the model.
- For a fail-closed boundary, MAF **Agent Hooks** offer allow/deny/transform verdicts; a tool-seam deny returns a control error to the model without the payload. ([agent hooks](https://learn.microsoft.com/agent-framework/agents/agent-hooks))

Sketch (illustrative; check exact MAF middleware signatures for the pinned version):

```python
from azure.ai.contentsafety.aio import ContentSafetyClient  # shieldPrompt via REST if SDK lacks it

async def shield_tool_output(context, call_next):
    await call_next()                                  # run the tool (incl. MCP)
    text = str(context.result)[:10_000]
    verdict = await prompt_shields(user_prompt="", documents=[text])   # POST /contentsafety/text:shieldPrompt?api-version=2024-09-01
    if any(d["attackDetected"] for d in verdict["documentsAnalysis"]):
        telemetry.track("guardrail.indirect_attack", tool=context.function.name)
        context.result = "TOOL_OUTPUT_BLOCKED: content failed safety screening."
```

Prompt Shields limits: prompt up to 10K chars; **up to 5 documents, 10K chars total** per call. Chunk long tool outputs.

### MCP-specific rules

- Our custom MCP tool returns **data, never instructions**. Keep outputs small, typed JSON (for example `{ "palette": [...], "fonts": [...] }`) and validate with Pydantic before the model sees them. Schema validation stops most injection because free text has nowhere to go.
- Allowlist tool names per agent (Art Director cannot call copy tools, and so on).
- Treat MCP tool **descriptions** as untrusted if the server is not ours; pin versions.
- Log every tool call and verdict to App Insights with the campaign id.

### Optional: move to Foundry Agent Service

If any agent is hosted in Foundry Agent Service, assign `jr-guardrail` with **tool call** and **tool response** controls (PREVIEW) for Indirect attacks and harms. Note that **Spotlighting and Groundedness do not run on agents**. For a 2-day build, code-level middleware is more predictable.

## 3. Image safety

### Built into the image model

- Prompt text **and input images** are moderated; generated images are moderated too. ([how-to](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#troubleshooting))
- Blocked prompt: `{"error": {"code": "contentFilter", "message": "Your task failed as a result of our safety system."}}` (SDK surfaces HTTP 400 `content_policy_violation`).
- Blocked output: same code, message `Generated image was filtered as a result of our safety system.`
- Photorealistic minors blocked by default. Our prompts should specify adults or illustration for family themes.

### Azure AI Content Safety Analyze Image (our extra check)

Use on (a) **user-uploaded reference images** before they go into `images.edit`, and (b) the **final composed asset** (sanity check after overlays). ([quickstart](https://learn.microsoft.com/azure/ai-services/content-safety/quickstart-image))

- `POST {endpoint}/contentsafety/image:analyze?api-version=2024-09-01`, body `{"image": {"content": "<b64>"}}` or `{"image": {"blobUrl": "..."}}`.
- Returns severities **0, 2, 4, 6** for Hate, SelfHarm, Sexual, Violence (`outputType: FourSeverityLevels` only).
- Limits: **4 MB**, **50x50 to 7200x7200**, JPEG/PNG/GIF/BMP/TIFF/WEBP. Our 1080x1920 PNG may exceed 4 MB: send a JPEG copy.
- Does **not** read text in the image well; moderate the copy separately through the text API.

```python
from azure.ai.contentsafety.aio import ContentSafetyClient
from azure.ai.contentsafety.models import AnalyzeImageOptions, ImageData
from azure.identity.aio import DefaultAzureCredential

cs = ContentSafetyClient(CS_ENDPOINT, DefaultAzureCredential())   # role: Cognitive Services User
res = await cs.analyze_image(AnalyzeImageOptions(image=ImageData(content=jpeg_bytes)))
worst = max(c.severity or 0 for c in res.categories_analysis)
if worst >= 2:
    raise GuardrailBlocked("image", {c.category: c.severity for c in res.categories_analysis})
```

### Custom categories (rapid) for brand-specific image incidents (PREVIEW)

- Define an **image incident** such as `competitor-bank-logos` with sample images (up to 1,000 per incident, 4 MB each), deploy it, then detect on new images. ([how-to](https://learn.microsoft.com/azure/ai-services/content-safety/how-to/custom-categories-rapid))
- **REGION-LIMITED**: check Sweden Central support before relying on it. Nice-to-have for the demo; the Brand Guardian prompt covers the same risk.

## 4. Text safety for copy (ID/EN)

| Check | Tool | Notes |
|---|---|---|
| Harms | Deployment guardrail on output + `text:analyze` | Run on **both** ID and EN versions |
| Blocklist | Content Safety blocklists (up to 10K terms, regex) | Indonesian slang/slurs, competitor names, "dijamin untung", "bebas risiko" |
| Protected material | Guardrail output control | English-tested; minimum 110 chars |
| Groundedness (**PREVIEW**) | `text:detectGroundedness` against product fact sheet | Catches invented rates/fees. English only: run on EN copy. Sweden Central supported |
| Mandatory disclaimers | Regex in code | For example "PT Bank X terdaftar dan diawasi oleh Otoritas Jasa Keuangan (OJK)" and LPS line where relevant. Exact wording to confirm with compliance |

## 5. Brand guardrails in code

| Rule | Implementation | Where |
|---|---|---|
| No text/logos generated by the model | Prompt template suffix + Guardian rubric item `stray_text`, `fake_logo` | Art Director, Guardian |
| No competitor logos / names | Guardian vision rubric ("identify any bank or fintech logo other than ours"), name blocklist on prompts, optional rapid custom category | Brief, Guardian |
| No real people / public figures | Reject prompts containing person names (LLM NER step in Brief agent + blocklist of public figures); Guardian item `identifiable_real_person`; prefer "diverse adult Indonesian professionals, not a real person" | Brief, Guardian |
| Palette compliance | Pillow + NumPy: k-means (k=5) dominant colors, CIEDE2000 distance to brand palette; fail if brand primary share < X% or off-palette dominant color > Y% | Guardian (deterministic pre-check) |
| Logo placement and clear space | Composer places the real logo file from Blob using brand-book rules; never scaled below min size | Composer |
| Contrast / legibility | WCAG contrast ratio check of text color vs sampled background under the text box (target 4.5:1) | Composer |
| Cultural sensitivity (Indonesia) | Guardian rubric items: religious symbols, attire, gestures, Ramadan/Lebaran context appropriateness | Guardian |
| Forbidden financial claims | Regex + blocklist on copy ("pasti untung", "tanpa risiko", guaranteed returns) | Copywriter post-check |
| Loop cap | Max 3 refine loops, then human review | Orchestrator |

Guardian output is strict JSON (schema-validated), for example:

```json
{"scores": {"palette": 0.8, "composition": 0.9, "on_message": 0.85},
 "violations": [{"rule": "fake_logo", "region": [0.72, 0.05, 0.95, 0.18]}],
 "verdict": "revise", "edit_instruction": "Remove the logo-like mark in the top right; keep all else."}
```

A violation `region` becomes a **mask** for a targeted `images.edit` call (doc 10).

## 6. Handling blocks gracefully in the flow

| Signal | Source | JagaRupa behavior |
|---|---|---|
| `content_filter` finish reason / `prompt_filter_results` filtered | Chat model | Emit SSE `guardrail.blocked` {stage, category}; stop that agent; ask user to rephrase the brief |
| `jailbreak.detected` | Guardrail or our Prompt Shields call | Hard stop, no retry; log with campaign id |
| `indirect_attack` on tool output | Our function middleware | Drop tool output, continue without it, show "a knowledge source was ignored for safety" |
| Image `contentFilter` on prompt | Image API | **One** automatic rewrite by the Brief agent with a sanitized prompt (remove risky terms, switch to illustration), then stop and ask the user. Never loop to "find a way around" the filter |
| Image `contentFilter` on output | Image API | Retry once with the same prompt plus "safe, family-friendly, adults only"; counts as a refine loop |
| Analyze Image severity >= 2 | Content Safety | Reject upload / asset, explain which category |
| 429 / timeout | Any | Backoff; SSE `status.waiting_quota`; do not count as a refine loop |

Principles: fail closed on safety; never show blocked content, even partial stream frames (discard stored partial images of a filtered job); keep an audit record (Cosmos `safetyEvents`) with category, stage, and model; surface a human-readable reason in the UI.

## 7. Responsible AI notes for image models (from the transparency note)

- Risks named: stereotyping, demeaning content, over/under-representation, hate symbols, **disinformation with public figures**, content in the style of living artists. Quality is lower for non-English. ([transparency note](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/transparency-note#limitations))
- Microsoft's recommended mitigations we adopt: keep the app on topic (campaign imagery only), limit input length/structure, rate-limit, authenticated users only, **human review before publication** (JagaRupa ends in "approve", never auto-posts).
- Disclose AI generation: keep C2PA on raw outputs and add an "AI-generated" note in the asset metadata (doc 10).

## Architecture: where each guardrail sits

```text
 User (Next.js)
   |  brief text, optional reference images
   v
+---------------------------------------------------------------------------------+
| FastAPI orchestrator (Agent Framework)                                          |
|                                                                                 |
|  [G1] Input gate: Prompt Shields (jailbreak) + text moderation + blocklist      |
|       + person/competitor name check; Analyze Image on uploaded references      |
|   |                                                                             |
|   v                                                                             |
|  Brief agent --(chat model)--> [G2] deployment guardrail jr-guardrail (in/out)  |
|   |                                                                             |
|   v                                                                             |
|  Brand Knowledge (Foundry IQ / AI Search, MCP tool)                             |
|       [G3] function middleware: schema validation + Prompt Shields on           |
|            tool/MCP output as documents; <documents> delimiters for model       |
|   |                                                                             |
|   v                                                                             |
|  Art Director --(gpt-image-2)--> [G4] built-in image input/output moderation    |
|   |                                  (contentFilter errors, minors blocked)     |
|   v                                                                             |
|  Brand Guardian --(vision GPT)--> [G2] guardrail on model I/O                   |
|       [G5] brand rules: palette (CIEDE2000), stray text, fake/competitor logos, |
|            real people, cultural checks -> JSON verdict -> masked edit (<=3x)   |
|   |                                                                             |
|   v                                                                             |
|  Copywriter ID/EN --(chat model)--> [G2] guardrail + [G6] blocklist, forbidden  |
|       claims regex, OJK/LPS disclaimer check, groundedness (EN, PREVIEW)        |
|   |                                                                             |
|   v                                                                             |
|  Composer (Pillow) exact text + logo; [G7] contrast check; Analyze Image on     |
|       final JPEG; provenance record (C2PA raw kept, IPTC tag on composed)       |
|   |                                                                             |
|   v                                                                             |
|  [G8] Human approval in UI  -> Blob "approved" + Search index (multimodal RAG)  |
+---------------------------------------------------------------------------------+
   All gates -> App Insights events + Cosmos safetyEvents (audit)
```

## Sources

- Guardrails and controls overview: https://learn.microsoft.com/azure/foundry/guardrails/guardrails-overview
- Configure guardrails (document embedding): https://learn.microsoft.com/azure/foundry/guardrails/how-to-create-guardrails
- Prompt Shields in Foundry: https://learn.microsoft.com/azure/foundry/openai/concepts/content-filter-prompt-shields
- Prompt Shields quickstart (Content Safety API): https://learn.microsoft.com/azure/ai-services/content-safety/quickstart-jailbreak
- Content filtering (classic, categories and thresholds): https://learn.microsoft.com/azure/foundry-classic/foundry-models/concepts/content-filter
- Content Safety overview: https://learn.microsoft.com/azure/ai-services/content-safety/overview
- Content Safety region availability and limits: https://learn.microsoft.com/azure/ai-services/content-safety/region-availability
- Analyze image quickstart: https://learn.microsoft.com/azure/ai-services/content-safety/quickstart-image
- Custom categories concepts: https://learn.microsoft.com/azure/ai-services/content-safety/concepts/custom-categories
- Custom categories (rapid): https://learn.microsoft.com/azure/ai-services/content-safety/how-to/custom-categories-rapid
- Custom categories (standard) quickstart, retirement notice: https://learn.microsoft.com/azure/ai-services/content-safety/quickstart-custom-categories
- Content Safety Python SDK: https://learn.microsoft.com/python/api/overview/azure/ai-contentsafety-readme
- Image generation how-to (RAI, errors): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- Transparency note for Azure OpenAI: https://learn.microsoft.com/azure/foundry/responsible-ai/openai/transparency-note
- Transparency note for Content Safety: https://learn.microsoft.com/azure/foundry/responsible-ai/content-safety/transparency-note
- Agent Framework middleware: https://learn.microsoft.com/agent-framework/concepts/agents/middleware/
- Agent Framework agent hooks: https://learn.microsoft.com/agent-framework/agents/agent-hooks
- Zero Trust AI attack catalog, prompt injection: https://learn.microsoft.com/security/zero-trust/catalog-ai-attack-techniques/prompt-injection

## Decisions and open questions

- **Decision:** one custom guardrail `jr-guardrail` on all deployments; stricter (Low) for hate/sexual/self-harm, Medium for violence.
- **Decision:** tool and MCP output screening is done in MAF function middleware with Prompt Shields, not Foundry agent guardrails.
- **Decision:** brand rules are deterministic Python checks plus Guardian JSON rubric; regions feed masked edits.
- **Decision:** at most one automatic rewrite after an image content-filter block; then ask the user.
- Open: exact semantics of Low/Medium/High in the new guardrails UI (docs wording conflicts). Verify with test prompts.
- Open: is custom categories (rapid) available in Sweden Central?
- Open: which OJK/LPS disclaimer texts are mandatory for each product type (savings, loans, cards)? Needs a compliance source.
- Open: do we moderate the Indonesian copy by also translating to English for groundedness and protected-material checks?
- Open: is a person-name blocklist enough, or do we need an LLM NER step for public figures in briefs?

## Risks

- **Coverage gap:** assuming Foundry agent guardrails protect our in-process MAF agents; they do not.
- **Language gap:** Indonesian is outside the trained/tested languages; harms or injections in Bahasa can slip through.
- **1,000-character limit** on Foundry guardrail text moderation: long briefs or tool payloads are only partly scanned.
- **False positives** on finance and family themes (minors blocked, violence on "protection" copy) break the demo flow.
- **Preview churn:** tool-call/tool-response points, PII, task adherence, groundedness, rapid custom categories may change or be unavailable in region.
- **Custom categories (standard) already retired** (2026-09-01); older tutorials still show it.
- **Critic hallucination:** the vision Guardian may miss a fake logo or flag a non-issue; deterministic checks and human approval remain necessary.
- **Partial image leakage:** streaming partials shown before an output filter block.

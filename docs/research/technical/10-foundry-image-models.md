# 10. Image generation models in Microsoft Foundry (for the Art Director agent)

> Scope: which Foundry image model the Art Director should call, how to call it (generate vs edit), how to hit our channel sizes, and what it costs. Researched 2026-09-29 against Microsoft Learn (pages accessed that day; Learn does not print a "last updated" date in fetched content, so treat every number as "as of 2026-09-29"). Flags: **PREVIEW**, **REGION-LIMITED**, **ACCESS APPROVAL**, **RETIRING**.

> **Update 2026-09-29:** the image model is now a **user-selectable engine** (per run, with a tenant default) behind a provider abstraction. Default stays `gpt-image-2`; options `gpt-image-2.5-flare` (fast), `FLUX.2-pro` (alternative style, **no built-in content filter**, so Content Safety runs on every output) and `MAI-Image-2.6-Flash` (**PREVIEW**, East US only, opt-in); enterprise adds `gpt-image-2.5-sunburst`. New facts since this doc: `gpt-image-2`, `gpt-image-2.5-*`, `gpt-image-1.5` and MAI prices are now in the Retail Prices API (`gpt-image-2` image output USD 30 per 1M tokens); `gpt-image-2.5-*` is fixed at **5 RPM** at every tier and still absent from the region tables; FLUX outputs carry Content Credentials; MAI-Image-2.5 retires 2026-10-01. Models live in East US 2 ([21](21-region-placement.md)), not Sweden Central, and chat/vision roles moved to GPT-6. Catalog, capability matrix, per-engine cost and design: [22-model-selection](22-model-selection.md) sections 3 and 4.

## TL;DR

- **Do not build on `gpt-image-1`.** It is **limited access preview (ACCESS APPROVAL)** and is **RETIRING on 2026-10-23**, about 3.5 weeks from today. `dall-e-3` is already retired (2026-03-04). ([how-to](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e), [retirement schedule](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule))
- The current `gpt-image` family in Foundry: `gpt-image-1`, `gpt-image-1-mini`, `gpt-image-1.5`, `gpt-image-2`, `gpt-image-2.5-flare`, `gpt-image-2.5-sunburst` (the 2.5 pair shipped 2026-09-09). ([models sold by Azure](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure))
- **Recommended primary: `gpt-image-2`** (GA, no registration, arbitrary sizes in multiples of 16 px so we can request 1088x1088 / 1088x1920 and crop 4 px, retires 2027-10-21). **Draft/iteration tier: `gpt-image-1-mini`** (cheapest, fastest) if the portal lets us deploy it without approval. Try **`gpt-image-2.5-flare`** on day 0 if it shows up in our region (it is not yet in the region table).
- Default quota is **5 images per minute per deployment** for both gpt-image-1 series and gpt-image-2. With 3 channels x up to 3 refine loops we will hit this. Request more quota on day 0 and put a semaphore in front of the model. ([quotas](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#quotas-and-limits))
- Image models are **Global Standard only** in: East US 2, West US 3, Sweden Central, Poland Central, UAE North (no Southeast Asia / Indonesia). **Sweden Central** is the region that also has GPT-5.x vision models, AI Search agentic retrieval, and full Content Safety. See doc 17. ([region availability](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability))
- Outputs are always **base64** (no URLs), **PNG or JPEG** only (no WEBP on Azure), and carry **C2PA Content Credentials**. Our Pillow Composer step **re-encodes the image and strips that manifest**. Decide how to preserve provenance (see Risks).
- Never ask the model to render the headline, the logo, or legal text. Generate a clean visual with reserved negative space, then the Composer overlays exact text and the real logo.

## Status flags (as of 2026-09-29)

| Model | Lifecycle (retirement schedule) | Access (how-to page) | Retires | Notes |
|---|---|---|---|---|
| `gpt-image-1` (2025-04-15) | **PREVIEW** | **ACCESS APPROVAL** ([form](https://aka.ms/oai/gptimage1access)) | **2026-10-23** | Avoid |
| `gpt-image-1-mini` (2025-10-06) | GA | Listed as limited access preview (same form) | 2027-04-07 | **Docs conflict** on access; check in portal |
| `gpt-image-1.5` (2025-12-16) | GA | Listed as limited access preview ([form](https://aka.ms/oai/gptimage1.5access)) | **2026-12-16** | Short runway, also docs conflict |
| `gpt-image-2` (2026-04-21) | GA | GA, no form | 2027-10-21 | **Recommended** |
| `gpt-image-2.5-flare` (2026-09-09) | GA | GA | 2027-09-09 | "Fastest high-quality everyday"; **not yet in region table** |
| `gpt-image-2.5-sunburst` (2026-09-09) | GA | GA | 2027-09-09 | "Most capable, editing precision"; **not yet in region table** |
| FLUX.2-pro / FLUX.2-flex / FLUX.1-Kontext-pro / FLUX-1.1-pro | GA | Standard deployment | none listed | Multi-reference on FLUX.2 is **PREVIEW** (API only) |
| MAI-Image-2.5 / 2.5-Flash / 2.5-Pro / 2.6 / 2.6-Flash | **PREVIEW** | Standard deployment | 2.5 family **2026-10-01** | Not recommended for us |

The how-to page and the retirement schedule disagree on whether `gpt-image-1-mini` and `gpt-image-1.5` still need registration. Treat "can I deploy it in the portal right now?" as the source of truth on day 0.

## Capabilities comparison

From the [models and capabilities table](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#models-and-capabilities):

| Aspect | gpt-image-1-mini | gpt-image-1 / 1.5 | gpt-image-2 | gpt-image-2.5 flare / sunburst |
|---|---|---|---|---|
| Inputs | text + image | text + image | text + image | text + image |
| Sizes | 1024x1024, 1024x1536, 1536x1024 | same 3 sizes | Custom WxH: both edges multiple of 16, long edge up to 3840, aspect up to 3:1, 655,360 to 8,294,400 px | Same as gpt-image-2; above 2560x1440 is experimental |
| Quality | low / medium / high (default **medium**) | low / medium / high (default high) | low / medium / high (low tuned for latency) | low / medium / high / xhigh / max / auto |
| Images per request (`n`) | 1-10 | 1-10 | 1-10 | 1-10 |
| Edit / inpainting | yes | yes | yes, improved | yes |
| `input_fidelity` | **not supported** | yes | not stated, verify | not stated, verify |
| Face preservation | no | yes | yes | not stated |
| Positioning | cheap, fast, bulk | realism, instruction following | high-res/4K, broad aspect ratios, higher latency and cost | flare: speed/cost; sunburst: highest fidelity |

Common to all gpt-image models:

- Prompt limit: **4,000 characters**. ([models sold by Azure](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure#image-generation-models))
- Output: **base64 only** (`response_format` not supported). `output_format`: `png` (default) or `jpeg`. **WEBP not supported** on Azure. `output_compression` 0-100 for JPEG.
- `background: "transparent"` with `output_format: "png"`. The edit section says "GPT-image-1 only" for transparency. Treat transparency on gpt-image-2 as **unverified**.
- Streaming: `stream=true` plus `partial_images` 0-3 on gpt-image-1 series and gpt-image-2.
- Latency: docs say **typically 10-30 s**, **up to 60 s** for complex prompts. Square is fastest; `low` quality is fastest.

## Generate vs edit

| Need in JagaRupa | API | Key params |
|---|---|---|
| First visual from the brief | `images.generate` | `prompt`, `size`, `quality`, `n`, `output_format` |
| Keep bank mascot / product card / style consistent | `images.edit` with **reference images** | `image=[...]` up to **16** input images, each < 50 MB, PNG/JPG |
| Guardian says "fix only the background" | `images.edit` + `mask` | Mask PNG, same size as input, **alpha = 0 where the model may paint** |
| Guardian says "keep everything, change the color of the shirt" | `images.edit` + `input_fidelity="high"` | Better preservation of faces and unrelated areas; **not on 1-mini**; costs more input tokens |
| Isolated product or mascot asset for layering | `images.generate` + `background="transparent"` | PNG only; verify on gpt-image-2 |

Edit endpoint (deployment style): `POST https://<resource>.openai.azure.com/openai/deployments/<deployment>/images/edits?api-version=<ver>` as **multipart/form-data** (not JSON). With the v1 surface the OpenAI SDK handles this. ([edit API](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#call-the-image-edit-api))

There is also an image generation path through the **Responses API** (multi-turn image editing inside a conversation). For JagaRupa the plain Images API is simpler and more deterministic per step, which suits a critic loop.

## Channel sizes: how to get them

Our specs versus what the models can emit:

| Channel spec | gpt-image-2 request (multiple of 16, within limits) | Post-process | gpt-image-1-mini request | Post-process |
|---|---|---|---|---|
| IG feed 1080x1080 | `1088x1088` | center crop 4 px each side | `1024x1024` | upscale 5.5% (LANCZOS) |
| Story / Reels 1080x1920 | `1088x1920` | crop 4 px left/right | `1024x1536` (2:3) | scale to 1280x1920, center crop to 1080 |
| FB/LinkedIn link 1200x628 | `1216x640` (778,240 px, ok) | resize to 1200x631.6 then crop to 628 | `1536x1024` | scale to 1200x800, crop 628 (loses a lot vertically) |
| Web hero 1920x1080 | `1920x1088` | crop 8 px | `1536x1024` | scale + crop |
| Display 300x250 | `960x800` (768,000 px) | downscale to 300x250 | `1024x1024` | crop + downscale |
| Leaderboard 728x90 (8:1) | **not possible** (max 3:1) | generate 3:1 background, crop a strip, or compose flat brand pattern in Pillow | not possible | same |

Rules of thumb:

- Tell the model the **safe area** in the prompt ("leave the top 30% as calm, empty sky for a headline"; "keep the subject inside the central 80%") so crops never cut the subject.
- Always generate at or above target size; downscale is safe, upscale above ~15% gets soft.
- Minimum pixel count on gpt-image-2 is 655,360, so tiny banners must be generated larger and downscaled.
- `size="auto"` can return edges that are not multiples of 16. Always pass an explicit size.

## Text inside images

- gpt-image models render short English text far better than DALL-E did, but still misspell, especially **Bahasa Indonesia**, small type, numbers (interest rates, fees), and legal lines. The transparency note also says models are trained primarily on English and perform worse in other languages. ([transparency note](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/transparency-note#limitations))
- Policy for JagaRupa: prompt with "no text, no letters, no logos, no watermarks"; the **Composer overlays exact copy and the real logo file**; the **Brand Guardian** checks for stray glyphs and fake logos and triggers a masked edit if found.
- Do not rely on edit/reference images to reproduce the logo pixel-perfect. Use references for style and mascot consistency only.

## Pricing (token-based)

Azure Retail Prices API, Sweden Central, Global Standard, queried 2026-09-29 ([pricing page](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/)):

| Meter (per 1M tokens) | gpt-image-1 | gpt-image-1-mini |
|---|---|---|
| Text input | $5.00 | $2.00 |
| Image input | $10.00 | $2.50 |
| Cached text / image input | $1.25 / $2.50 | $0.20 / $0.25 |
| **Image output** | **$40.00** | **$8.00** |

- `gpt-image-1.5`, `gpt-image-2`, and `gpt-image-2.5-*` prices were **not returned** by the Retail Prices API on 2026-09-29. Check the pricing page or the portal deployment blade. Docs describe gpt-image-2 as "higher latency and cost".
- Output token counts depend on size and quality. OpenAI's published counts for gpt-image-1 at 1024x1024 are roughly 272 (low), 1,056 (medium), 4,160 (high). That gives about **$0.011 / $0.042 / $0.17 per square image** for gpt-image-1 and roughly one fifth of that for 1-mini. Portrait/landscape cost about 1.5x. Treat as estimates; **log `usage` from every response** to get real numbers.
- Edits add **image input tokens** for each reference image, and `input_fidelity="high"` adds more. Partial images in streaming may add output tokens.
- FLUX (Foundry, Global): FLUX-1.1-pro and FLUX.1-Kontext-pro **$0.04 per image**; FLUX.2-pro **$0.03 first megapixel + $0.015 per extra megapixel** (Retail Prices API).

## Quota, limits, errors

| Item | Value |
|---|---|
| Default rate | **5 images/min per deployment** (gpt-image-1 series and gpt-image-2) |
| Increase | Quota page in Foundry portal ([manage quota](https://learn.microsoft.com/azure/foundry/openai/how-to/quota)) |
| 429 | Back off with jitter; respect `retry-after` |
| 401 with managed identity | Identity needs **Cognitive Services OpenAI User** (or Foundry User) on the resource |
| Content filter (prompt) | `error.code = "contentFilter"` / `content_policy_violation`, message "Your task failed as a result of our safety system." |
| Content filter (output) | Same code, message "Generated image was filtered as a result of our safety system." |
| Timeout | Use streaming; client timeout at least 120 s |

## Built-in content filtering and RAI

- Input and output moderation runs on **all** image models; prompts **and input images** are checked. The deployment's guardrail (default `Microsoft.DefaultV2`) applies. ([RAI section](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#responsible-ai-and-image-generation))
- **Photorealistic images of minors are blocked by default** (request form exists; enterprise tier auto-approved). A "family saving for school" banking campaign can hit this. Brief the model toward adults or illustrated styles.
- Public figures can ask OpenAI to opt out of depiction, but lookalikes are still possible. We block real-person names in code (doc 13).
- Turning filters off needs the **modified guardrails** approval. Not needed for us.

## C2PA Content Credentials

- Every image from Azure OpenAI image models carries a signed **C2PA manifest**: `description: "AI Generated Image"`, `softwareAgent: "Azure OpenAI ImageGen"`, `when`. No setup needed. Verify at contentcredentials.org/verify or with CAI open-source tools. ([content credentials](https://learn.microsoft.com/azure/foundry/openai/concepts/content-credentials))
- **Our Composer (Pillow) writes a new file, so the manifest is lost.** Options, simplest first:
  1. Keep the raw model output (with manifest) in Blob next to the composed asset and link them in Cosmos (provenance record).
  2. Write IPTC/XMP `DigitalSourceType = trainedAlgorithmicMedia` into the composed PNG/JPEG.
  3. Re-sign the composed asset with the CAI `c2pa-python` library, using the original as an "ingredient". Needs our own signing certificate, so **pilot only**.
- FLUX and MAI outputs: Content Credentials are documented for **Azure OpenAI** image models only. Treat FLUX provenance as **unverified**.

## FLUX in Foundry (alternative, not primary)

| Model | Endpoint | Inputs | Notes |
|---|---|---|---|
| FLUX.2-pro | BFL provider API `/providers/blackforestlabs/v1/flux-2-pro` | text + up to 8 images (**PREVIEW** multi-ref) | Grounded, flexible |
| FLUX.2-flex | BFL provider API | text + up to 10 images (**PREVIEW** multi-ref) | `guidance`, `steps` controls |
| FLUX.1-Kontext-pro | Images API (`/images/generations`, `/images/edits`) or BFL API | text + 1 image | Character consistency, editing |
| FLUX-1.1-pro | Images API or BFL API | text | Fast, cheap |

- Much wider region spread (most Global Standard regions incl. Japan East, Korea Central, Australia East). Southeast Asia is **not** listed. ([FLUX how-to](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-flux))
- Useful as a **fallback** if gpt-image quota or access blocks us, since Kontext-pro speaks the same Images API. Different prompt style, no `quality` knob, and FLUX.2 needs the provider API.

## Python SDK (async, Entra ID, v1 endpoint)

Microsoft's sample uses the `openai` package against the **v1** surface with a bearer token provider (`pip install openai azure-identity`). ([streaming sample](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#streaming))

```python
import base64
from openai import AsyncOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

cred = DefaultAzureCredential()  # uses AZURE_CLIENT_ID for user-assigned MI in ACA
token_provider = get_bearer_token_provider(cred, "https://cognitiveservices.azure.com/.default")
# MS Learn's sample uses scope "https://ai.azure.com/.default"; either should work on a Foundry resource, verify.

client = AsyncOpenAI(
    base_url="https://<foundry-resource>.openai.azure.com/openai/v1/",
    api_key=token_provider,
)

# 1) Generate (stream partials to the UI over SSE)
stream = await client.images.generate(
    model="gpt-image-2",           # deployment name
    prompt=art_prompt,             # <= 4000 chars, "no text, no logos"
    size="1088x1920",
    quality="medium",
    output_format="png",
    stream=True,
    partial_images=2,
)
async for event in stream:
    if event.type == "image_generation.partial_image":
        await sse.send("art.partial", {"idx": event.partial_image_index, "b64": event.b64_json})
    elif event.type == "image_generation.completed":
        final_b64 = event.b64_json

# 2) Masked edit after Guardian feedback
result = await client.images.edit(
    model="gpt-image-2",
    image=[open("draft.png", "rb"), open("mascot_ref.png", "rb")],
    mask=open("mask_background.png", "rb"),    # alpha=0 where editing is allowed
    prompt="Replace the background with a calm teal gradient; keep the person unchanged.",
    size="1088x1920",
    # input_fidelity="high",  # gpt-image-1 / 1.5 only, not 1-mini; verify for gpt-image-2
)
png_bytes = base64.b64decode(result.data[0].b64_json)
```

Notes:

- If the async callable `api_key` pattern fails with the installed SDK version, fall back to `AsyncAzureOpenAI(azure_endpoint=..., azure_ad_token_provider=token_provider, api_version="2025-04-01-preview")`. The how-to REST samples use `api-version=2025-04-01-preview` (deployment URL) or `api-version=preview` (v1 URL).
- Streaming event type names above follow the Learn sample (`image_generation.partial_image`). Check the completed-event name in the SDK version you pin.
- Set the `user` parameter to the campaign or user id for abuse monitoring traceability.

## Recommendation for JagaRupa

1. **Day 0, first hour:** in the Sweden Central Foundry resource, try to deploy `gpt-image-2`, `gpt-image-2.5-flare`, and `gpt-image-1-mini`. Keep whatever deploys. File the quota increase immediately.
2. **Art Director final renders:** `gpt-image-2`, `quality="medium"` for loops, `high` only for the approved final. Exact channel sizes via 16-px rounding and a 4-8 px crop.
3. **Cheap drafts / thumbnails** (optional): `gpt-image-1-mini` `low`, if deployable. Otherwise `gpt-image-2` `low`.
4. **Refine loop:** prefer **masked edits** over full regenerations (cheaper, keeps approved parts). Cap at 3 loops, as planned.
5. **Text and logo:** always Composer overlay, never model-rendered.
6. **Provenance:** store raw output with C2PA manifest in Blob, add IPTC `trainedAlgorithmicMedia` to composed files, record lineage in Cosmos.
7. **Fallback (updated 2026-09-29):** the next allowed engine in `IMAGE_MODEL_FALLBACK_ORDER` (`gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash`), announced to the user via the `image.engine_switched` SSE event ([22 section 4](22-model-selection.md#4-selectable-image-engine-design)).
8. **Engine choice (added 2026-09-29):** the user picks the engine per run from the tenant allowlist; the workflow adapts to each engine's capabilities (mask, references, sizes, streaming, content filter).

## Sources

- Image generation how-to (models table, API options, edit API, quotas, errors, RAI): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- Foundry Models sold by Azure (image models, FLUX, MAI, prompt limits): https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure
- Region availability for Foundry Models sold by Azure: https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
- Model retirement schedule: https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule
- Content Credentials: https://learn.microsoft.com/azure/foundry/openai/concepts/content-credentials
- Transparency note for Azure OpenAI: https://learn.microsoft.com/azure/foundry/responsible-ai/openai/transparency-note
- FLUX in Foundry: https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-flux
- Manage Azure OpenAI quota: https://learn.microsoft.com/azure/foundry/openai/how-to/quota
- Azure Retail Prices API (queried 2026-09-29): https://prices.azure.com/api/retail/prices
- Azure OpenAI pricing page: https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/
- C2PA / Content Authenticity Initiative tools: https://opensource.contentauthenticity.org/

## Decisions and open questions

- **Decision:** default engine `gpt-image-2` (user-selectable per run since 2026-09-29, see [22](22-model-selection.md)); do not use `gpt-image-1` (approval plus 2026-10-23 retirement).
- **Decision:** exact sizes via 16-px rounding and crop; leaderboard-style banners composed in Pillow.
- **Decision:** text and logos only via Composer overlay.
- Open: is `gpt-image-1-mini` deployable without approval in our subscription (docs conflict)?
- Open: is `gpt-image-2.5-flare` available in Sweden Central yet, and at what price?
- Open: does gpt-image-2 support `background="transparent"` and `input_fidelity`? Test on day 0.
- Open: actual per-image cost for gpt-image-2 (not in Retail Prices API); log `usage` on every call.
- Open: can the hackathon subscription get a quota increase above 5 images/min within 2 days?
- Open: C2PA re-signing for composed assets, needed for the pilot or is a provenance record enough?

## Risks

- **Access/retirement:** any plan still pointing at `gpt-image-1` breaks within a month and may never get approved in time.
- **Quota:** 5 images/min per deployment makes a 3-channel x 3-loop campaign take minutes; demo can stall on 429s.
- **Latency:** 10-60 s per image; three channels in parallel still means 30-60 s wall time per loop. Streaming partials is key for perceived speed.
- **Docs drift:** access state and region tables disagree across pages; the 2.5 models are 3 weeks old.
- **Region lock-in:** image models are not in any Asia region; data leaves Indonesia (Global Standard processing). Matters for a real bank pilot.
- **Content filter false positives** on finance/family imagery (for example minors), killing a loop mid-demo.
- **Text artifacts** (fake letters, pseudo-logos) slipping past the Guardian.
- **Provenance loss** when Pillow re-encodes the image.
- **Cost unknowns** for gpt-image-2 / 2.5 until measured.

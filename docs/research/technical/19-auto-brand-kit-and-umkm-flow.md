# 19. Auto Brand Kit and the UMKM flow ("one engine, two tiers")

> Scope: how JagaRupa serves Indonesian UMKM (micro and small businesses, no brand book, phone-first) with the same engine that serves the enterprise/bank tier. Covers the Auto Brand Kit agent, product-preserving generation with `gpt-image-2`, marketplace channel rules, the mobile UX, cost controls, multi-tenancy, and the shared architecture. Builds on docs 10 to 18 (Sweden Central, `gpt-image-2`, Agent Framework workflow in FastAPI, Brand Guardian loop max 3, Foundry IQ, push-mode AI Search, custom MCP server, Content Safety, Container Apps job pattern with resumable SSE). Researched 2026-09-29. Flags: **PREVIEW**, **REGION-LIMITED**, **RETIRING**, **UNVERIFIED**.

> **Update 2026-09-29:** text and vision roles move to **GPT-6**: Brand Kit extraction (color naming, tone) and the first-pass Guardian/Slop check run on `chat` (`gpt-6-luna`); the final Guardian verdict runs on `vision-judge` (`gpt-6-sol`). The **image engine is user-selectable** per run with a tenant default (`settings.imageEngineDefault`, `settings.imageEnginesAllowed`); the UMKM allowlist is `gpt-image-2` (default), `gpt-image-2.5-flare` and `FLUX.2-pro`, each shown with an IDR cost preview. Engines without masks (FLUX, MAI) fall back to composite-in-code, which the composite-back pipeline below already supports. `gpt-image-2` pricing is now in the Retail Prices API: a UMKM run costs about USD 0.148, about 0.127 with the 2-loop cap. See [22-model-selection](22-model-selection.md).

## TL;DR

- **One engine, two tiers.** Both tiers produce the same artifact: a **Brand Guardian rubric** in the exact shape of `research/assets/brand-book-spec.md` section 12. Enterprise gets it from the brand book PDF (Foundry IQ + human curation). UMKM gets it from the **Auto Brand Kit** agent (logo + 3 to 10 product photos + 5 optional questions). The Guardian, Art Director, Composer, and MCP tools never branch on tier; they only read `rubric` + `rules_packs`.
- **Palette = code first, GPT second.** k-means in Pillow / `colorthief` over the logo and masked product pixels, merged in CIELAB, WCAG contrast computed in code; a vision GPT only **names** colors (Bahasa Indonesia), assigns roles, and sanity-checks. Fonts come from a **whitelist of bundled OFL fonts**, so the Composer can always render them.
- **UMKM brand kit storage:** Cosmos DB is the source of truth (versioned JSON). Render a markdown brand book into Blob for the user to download, but **do not create a Foundry IQ knowledge base per UMKM tenant** (Basic tier caps knowledge bases at 15 per service, indexing delay hurts onboarding, and the kit fits in the prompt). Keep Foundry IQ for enterprise plus **one shared "UMKM playbook" KB** (marketplace and claims guidance).
- **Product preservation is a pipeline, not a parameter.** On Azure, `gpt-image-2` edit supports up to 16 input images and masks (GA). OpenAI documents that `gpt-image-2` **always** processes inputs at high fidelity and does **not** accept `input_fidelity`, and that GPT Image masking is **prompt-based and not pixel-exact**. So: segment the product, let the model paint only the scene, then **composite the original product pixels back** and verify with pHash + SSIM + color delta + a vision GPT "same product?" judgement.
- **Azure AI Vision background removal is RETIRED** (2025-03-31). `background="transparent"` is documented on Azure for **gpt-image-1 only** (itself RETIRING 2026-10-23). Use an open-source segmenter in the `api` container (rembg / BiRefNet / Florence-2, MIT-licensed; Microsoft's own retirement note points to Florence-2).
- **WhatsApp via Azure Communication Services is RETIRING.** ACS Advanced Messaging (WhatsApp) retires **2028-09-30**, and **new customers cannot sign up from 2026-10-23** (24 days from today); new ACS phone numbers are already closed to new customers. Drop the ACS WhatsApp entry point; use **Web Share API "share to WhatsApp"** from the PWA instead.
- **Marketplace specs:** only Meta (Instagram API, WhatsApp media) specs were verified on official pages. Shopee, Tokopedia, and TikTok Shop seller-centre pages are login/JS-gated; their numbers below are **UNVERIFIED** (secondary sources) and must be checked in Seller Centre before the demo. Safe default for all marketplaces: **1:1, 1200x1200 JPEG, under 2 MB, product fills about 70 to 85 percent, no text on the main image.**
- **UMKM cost:** one 9:16 "master" scene per campaign, crop 1:1 and 4:5 from it, `low` for previews and `medium` for finals, never `high`. At OpenAI list prices (Azure gpt-image-2 price still not in the Retail Prices API) that is roughly **USD 0.06 to 0.15 per 3-format pack** including edits and Guardian calls. Enforce with per-tenant credits and per-tenant rate limits in front of the shared 5 images/min quota.

## Status flags (as of 2026-09-29)

| Item | Status | Source |
|---|---|---|
| `gpt-image-2` generate + edit, masks, up to 16 input images (< 50 MB each, PNG/JPG) | GA on Azure, Global Standard, Sweden Central | [Learn: image generation](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e) |
| `input_fidelity` on `gpt-image-2` | Azure docs: "not supported by gpt-image-1-mini", silent on gpt-image-2. OpenAI docs: **omit it for gpt-image-2; inputs are always high fidelity** | [Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#input-fidelity), [OpenAI guide](https://developers.openai.com/api/docs/guides/image-generation) |
| `background="transparent"` | Azure: **gpt-image-1 only**. OpenAI: supported on gpt-image-2.5 flare/sunburst. gpt-image-2: **UNVERIFIED**, assume no | same |
| `gpt-image-2.5-sunburst` ("best when editing precision matters most") | GA, **not in the region table yet** (REGION-LIMITED, test in portal) | [Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e) |
| Azure AI Vision background removal / Segment API | **RETIRED 2025-03-31** | [Learn: background removal](https://learn.microsoft.com/azure/ai-services/computer-vision/how-to/background-removal) |
| ACS Advanced Messaging for WhatsApp | **RETIRING 2028-09-30**; no new customer sign-ups from **2026-10-23** | [ACS retirement guide](https://aka.ms/acs-retirement-and-breaking-changes-guide) |
| Foundry IQ knowledge bases | Basic: 15 KBs and 15 knowledge sources per service; S1: 50 | [Search limits](https://learn.microsoft.com/azure/search/search-limits-quotas-capacity) |
| Default image quota | 5 images/min per deployment | doc 10 |

---

## 1. Auto Brand Kit agent

### 1.1 Inputs (UMKM onboarding, under 3 minutes on a phone)

| Input | Required | Notes |
|---|---|---|
| Logo | Yes (or "no logo yet") | PNG/JPG/HEIC; often a photo of a sticker, banner, or WhatsApp profile picture |
| 3 to 10 product photos | Yes | From the phone camera or gallery; varied angles; at least 1 on a plain background helps |
| 5 quick questions (Bahasa Indonesia) | Optional, pre-filled by the agent | 1) Nama usaha, 2) Jual apa (kategori), 3) Siapa pembelinya, 4) Tiga kata yang menggambarkan usaha Anda, 5) Jualan di mana (Shopee, Tokopedia/TikTok Shop, Instagram, WhatsApp) |

The agent drafts answers from the photos first ("Sepertinya Anda menjual keripik singkong pedas, benar?"), so most users only tap "Ya".

### 1.2 Workflow (Agent Framework, fan-out then fan-in)

```text
KitRequest
   |
   v
[ingest] (code) EXIF rotate, HEIC->JPEG (pillow-heif), downscale to 2048 px, Content Safety Analyze Image, pHash dedupe
   |
   +--------------------+----------------------+-----------------------+
   v                    v                      v                       v
[logo_clean] (code)  [segment] (code)      [palette] (code)        [photo_analyst] (vision GPT, structured)
 rembg/BiRefNet cut   product masks per     k-means on logo +       category, lighting, backgrounds,
 trim, pad, light/    photo, bbox, area %   masked product pixels,  props, label text (OCR),
 dark/mono variants                         merge in LAB, WCAG      photo quality issues
   +--------------------+----------------------+-----------------------+
   v
[kit_synthesizer] (GPT, structured output = BrandKit pydantic model)
   names colors, assigns roles, picks fonts from whitelist, tone of voice, photo style, do/don't
   |
   v
[kit_validator] (code) schema, hex format, contrast pairs recomputed, fonts exist, banned terms merged
   |
   v
[human_review] (HITL request) kit card in the PWA: swap colors, pick 1 of 3 fonts, edit tagline
   |
   v
KitApproved(version=1) -> Cosmos `brands` + Blob brandbook.md + logo variants
```

Use Agent Framework fan-out/fan-in edges and the human-in-the-loop request/response pattern already covered in doc 12. Only two LLM calls are required (`photo_analyst`, `kit_synthesizer`); everything measurable is code, so the kit is reproducible and cheap.

### 1.3 Palette extraction (code, then GPT)

1. **Pixels to sample:** logo foreground (alpha from `logo_clean`) weighted 0.6; product foreground pixels (alpha from `segment`) weighted 0.4. Exclude backgrounds, near-white (L* > 95) and near-black (L* < 8) unless they dominate the logo.
2. **Cluster:** `Image.quantize(colors=8, kmeans=4)` in Pillow or `ColorThief(...).get_palette(color_count=8, quality=5)`; cluster in RGB, then **merge in CIELAB** where CIEDE2000 < 10 (the rubric already uses CIEDE2000 tolerance 12).
3. **Rank:** by weighted area and chroma; top 1 or 2 from the logo become `primary`, product colors become `secondary`, the highest-chroma small cluster becomes `accent`, plus 2 neutrals derived from primary (dark and light tint).
4. **Contrast:** compute WCAG ratios for every text/background pair in code; keep pairs >= 4.5 as `approved_pairs`.
5. **GPT step (vision, one call):** gets the swatches + logo + 2 product photos; returns Bahasa names ("Merah Cabai", "Krem Singkong"), role confirmation, and flags ("accent comes from a price sticker, drop it"). GPT cannot invent hex values; the validator rejects any hex not in the code palette.

```python
from PIL import Image
def palette(img: Image.Image, alpha: Image.Image, k: int = 8) -> list[tuple[str, float]]:
    rgb = img.convert("RGB")
    rgb.putalpha(alpha)                              # foreground only
    small = rgb.resize((256, 256))
    px = [p[:3] for p in small.getdata() if p[3] > 200]
    fg = Image.new("RGB", (len(px), 1)); fg.putdata(px)
    q = fg.quantize(colors=k, kmeans=4)
    counts = sorted(q.getcolors(), reverse=True)     # [(count, index)]
    pal = q.getpalette()
    total = sum(c for c, _ in counts)
    return [("#%02X%02X%02X" % tuple(pal[i*3:i*3+3]), c / total) for c, i in counts]
```

### 1.4 Logo cleanup

- Background removal with the same open-source segmenter used for products (section 2.4), then trim, pad to square, and produce `logo_primary.png` (transparent), `logo_on_dark.png`, `logo_mono_white.png`, `logo_mono_black.png` in code.
- Quality gate (vision GPT + code): min 400 px short edge after trim, not heavily skewed, not a screenshot with UI chrome. If it fails, the PWA asks for a better photo ("Foto logo dari depan, cahaya terang").
- **Never regenerate or "improve" the logo with gpt-image.** It is the owner's mark; model output would alter it and doc 10 already rules out model-rendered logos. A "logo refresh" idea is out of scope.
- "No logo yet": the Composer uses a text wordmark in the chosen font (business name), flagged `logo.source = "wordmark"`.

### 1.5 Typography, tone, photography style, do/don't

| Section | Method | Output |
|---|---|---|
| Typography | GPT classifies the logo lettering (geometric sans, humanist sans, rounded, serif, script, handwritten) and the category, then picks **from a whitelist** of OFL fonts bundled in the Composer image: Plus Jakarta Sans, Poppins, Inter, Nunito, Montserrat, Baloo 2, Lora, Playfair Display, DM Serif Display, Caveat | `headline`, `body`, `legal` fonts + weights + 2 alternates |
| Tone of voice | From Q&A + category + channels | 3 principles, sapaan (`kak` / `kamu` / `Anda`), emoji policy, sample captions ID + EN, banned terms (defaults + category pack) |
| Photography style | `photo_analyst` over the owner's photos | lighting, background, props, angle, color grade; a **scene library** of 5 prompts ("meja kayu, cahaya pagi, daun pisang") |
| Do / don't | GPT from all of the above + category rules pack | 5 + 5 short bullets in Bahasa |

### 1.6 Output schema: tier-agnostic

The kit has two parts: `profile` (human-facing, rendered as the brand card and brand book) and `rubric` (Guardian-facing, **same keys as brand-book-spec.md section 12**). Enterprise rubrics are authored from the PDF; UMKM rubrics are generated from a **tier template** plus the kit. The Guardian only reads `rubric` and the resolved `rules_packs`.

```yaml
brand_kit:
  tenant_id: t_umkm_8f2c
  brand_id: b_keripik_mak_ijah
  tier: umkm                       # umkm | enterprise
  version: 3
  source: auto_brand_kit           # auto_brand_kit | brand_book_pdf
  rules_packs: [channel/marketplace-id@1, channel/meta@1, category/food-id@1]
  profile:
    name: "Keripik Mak Ijah"
    category: food_snack
    logo: {primary: blob://.../logo_primary.png, variants: [on_dark, mono_white, mono_black], source: upload}
    tone: {principles: ["hangat", "jujur", "seru"], sapaan: kak, emoji: "max 2 per caption"}
    photography: {lighting: "natural pagi", backgrounds: ["kayu", "anyaman bambu"], scene_library: [...]}
    do: [...]
    dont: [...]
    products:
      - {product_id: p1, name: "Keripik Singkong Balado 200 g", cutout: blob://.../p1_cutout.png, phash: "e3c1...", label_text: "MAK IJAH BALADO"}
  rubric:                          # identical shape to brand-book-spec.md section 12
    id: umkm-b_keripik_mak_ijah
    version: "3.0.0"
    brand: "Keripik Mak Ijah"
    scoring: {scale: {min: 0, max: 5}, formula: "sum(weight * score / 5)", pass_threshold: 75, min_criterion_ratio: 0.6}
    refine: {max_loops: 2, on_exhaustion: "return_best_with_notes", feedback_targets: [art_director, copywriter, composer]}
    evaluation_order: [code, text, vision]
    hard_gates:
      - {id: PROD-01, method: code+vision, check: "product fidelity: product pixels match source cutout (see section 2.5)"}
      - {id: PROD-02, method: vision, check: "exactly one instance of each requested product; no invented variants or extra units"}
      - {id: CLM-HALAL-01, method: vision+code, check: "no halal logo unless tenant has a certificate number on file"}
      - {id: CLM-HEALTH-01, method: text, check: "no cure/medical claims (category pack)"}
      - {id: REG-SAFE-01, method: code, check: "Content Safety severity <= 2 (image and text)"}
      - {id: REG-AI-03, method: vision, check: "no AI-rendered text or fake logos in base image"}
      - {id: CH-MAIN-01, method: code, check: "marketplace main image: exact size, 1:1, no overlay text (channel pack)"}
    criteria:
      - {id: product_fidelity, weight: 25, method: [code, vision]}
      - {id: logo_integrity, weight: 10, method: [code, vision]}
      - {id: color_palette, weight: 10, method: [code],
         palette: {primary: {merah_cabai: "#B3261E"}, secondary: {krem_singkong: "#F2E3C6"}, accent: {hijau_daun: "#3C7A3B"}, neutral: {arang: "#222222", putih: "#FFFFFF"}},
         forbidden: [{name: neon_green, hex: "#39FF14", delta_e: 20, max_area_pct: 1}]}
      - {id: typography_legibility, weight: 10, method: [code], fonts: {headline: "Baloo 2 800", body: "Nunito 600"}}
      - {id: imagery_style, weight: 20, method: [vision]}
      - {id: copy_and_tone, weight: 10, method: [text]}
      - {id: composition_channel_fit, weight: 15, method: [code, vision]}
    banned_terms: {superlatives: {id: ["terbaik", "nomor satu", "paling"], severity: MINOR}, health: {id: ["menyembuhkan", "obat"], severity: BLOCKER}}
    output_schema: {verdict: "PASS | FAIL | ESCALATE", score: "0..100", loop: "0..2", hard_gate_failures: "[rule_id]", criteria_scores: "{...}", findings: "[...]"}
```

Tier differences are **data, not code**: enterprise adds `legal_and_claims` and `people_and_culture` criteria and OJK/LPS hard gates; UMKM adds `product_fidelity` and product hard gates. A criterion with `weight: 0` or absent is skipped. Superlatives are a MINOR finding for UMKM (normal marketplace language) but a hard gate for the bank (regulated). The halal and health rules are **UNVERIFIED policy placeholders**: Indonesian halal labelling (BPJPH) and food/cosmetic claims (BPOM) need a quick legal read before the pilot.

### 1.7 Where to store it: recommendation

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| Cosmos `brands` container, versioned JSON | Source of truth, fast point reads by `tenantId`, ETag concurrency, cheap | Not "searchable knowledge" | **Yes, both tiers** |
| Render `brandbook.md` (+ PDF later) into Blob | Human-readable, downloadable, shareable to printers or designers; same file format enterprise uses | None significant | **Yes**, generated on each version |
| Foundry IQ KB per UMKM brand | Uniform with enterprise | Basic tier: 15 KBs per service (S1: 50); indexer delay after onboarding; adds retrieval latency and cost for a 2 to 4 k token kit that fits in the prompt | **No** |
| One shared Foundry IQ KB "UMKM playbook" (marketplace rules, photo tips, claims guidance, halal/BPOM notes) | Keeps Foundry IQ visible in the UMKM story; one KB for all tenants; grounded advice with citations | Must curate content | **Yes (stretch)** |

The workflow's `brand_knowledge` node (doc 12) becomes tier-aware only at load time: enterprise = Foundry IQ retrieve over the brand book; UMKM = Cosmos point read of the kit (`rubric` + `profile`) plus optional playbook KB retrieve. Both emit the same `BrandContext`.

---

## 2. Product-preserving generation

### 2.1 What the model can and cannot promise

- Azure `images.edit`: up to **16 input images**, each < 50 MB PNG/JPG; `mask` PNG same size as the first image, alpha 0 where editing is allowed; GA. ([Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#call-the-image-edit-api))
- `input_fidelity`: Azure lists it as an edit option (not on 1-mini). OpenAI states that for `gpt-image-2` the parameter must be **omitted** because every input image is processed at high fidelity automatically, which also means **more input image tokens** per edit. Do not send it; verify on day 0 that the Azure deployment does not reject or require it. ([OpenAI guide](https://developers.openai.com/api/docs/guides/image-generation))
- Masking "is entirely prompt-based. The model uses the mask as guidance, but may not follow its exact shape with complete precision. If you provide multiple input images, the mask will be applied to the first image." (OpenAI guide.) So a mask **reduces** product drift but does **not guarantee** pixel identity. Label text, logos on packaging, and fine shapes can still change.
- Conclusion: guarantee fidelity in **code** (composite-back), use the model for the scene, lighting, and shadows.

### 2.2 Modes

| Mode | Use | How |
|---|---|---|
| A. Clean marketplace main image | Shopee/Tokopedia/TikTok main photo | No model call. Cutout on white or brand-light, soft code shadow, center at ~75 to 85 percent fill. Cheapest and 100 percent faithful |
| B. Background replacement / lifestyle scene | IG feed, story, marketplace gallery images 2 to 9 | `images.edit` with product placed on a canvas + mask + scene prompt + optional style references, then composite-back |
| C. Scene from references only | Mood variations, bundles | `images.edit` with product cutouts as references (no mask), then Guardian decides: pass fidelity, or composite-back, or fall back to B |

### 2.3 Mode B pipeline

```text
cutout (orig pixels + alpha)          target size, e.g. 1088x1920 (9:16 master)
   |                                           |
   +--> layout (code): scale + place product in safe zone, reserve text space per channel pack
   |
   v
canvas.png  = product on neutral grey (#808080) at final position
mask.png    = alpha 0 everywhere EXCEPT product (+2 px dilation kept opaque)
refs        = 0..3 of the owner's best photos or scene_library mood images (images 2..4)
prompt      = scene from profile.photography + "Keep the product exactly as it is, including its label text. Do not add text, logos or extra products. Natural contact shadow."
   |
   v
images.edit(model="gpt-image-2", image=[canvas, *refs], mask=mask, size="1088x1920", quality="low"|"medium")
   |
   v
composite-back (code): paste original product pixels with 1-2 px feathered alpha over the output;
                       keep the model's shadow under the product; optional light color match of the edge ring
   |
   v
crops: 1:1 (1088x1088 -> 1080 or 1200 via resize), 4:5 (1088x1360), from the same master
   |
   v
Guardian (product_fidelity + usual criteria)
```

```python
res = await client.images.edit(
    model="gpt-image-2",                     # deployment name
    image=[open("canvas.png", "rb"), open("ref_mood.jpg", "rb")],
    mask=open("mask.png", "rb"),             # applies to the first image only
    prompt=scene_prompt,                     # <= 4000 chars
    size="1088x1920", quality="medium", output_format="png",
    user=f"{tenant_id}:{job_id}",            # abuse monitoring traceability
)                                            # no input_fidelity for gpt-image-2
```

Composite-back can look "stickered" when scene lighting is strong. Mitigations: prompt for soft diffuse light matching the source photo (the `photo_analyst` already knows it), keep the model's contact shadow, and let the Guardian's vision check score "product looks naturally placed" under `imagery_style`. If it looks bad and the model's own rendering of the product passed the fidelity thresholds, prefer the model's version (better integration). The Guardian records which one shipped.

### 2.4 Segmentation (fallback and pre-step)

| Option | Status | Fit |
|---|---|---|
| Azure AI Vision 4.0 background removal | **RETIRED 2025-03-31**; Microsoft points to open-source Florence-2 segmentation | Not usable |
| `gpt-image-*` `background="transparent"` | Azure docs: gpt-image-1 only (RETIRING 2026-10-23); gpt-image-2.5 per OpenAI docs; gpt-image-2 UNVERIFIED. Output is **regenerated pixels**, not the original product | Not for fidelity; ok for decorative assets |
| **rembg** (U2-Net / ISNet / BiRefNet models, MIT) in the `api` container, CPU | Mature, 1 to 3 s per 1024 px image on 1 vCPU (estimate, measure) | **Recommended** |
| Florence-2 (MIT) / BiRefNet directly | Better edges on hair/transparent packaging; bigger model, slower on CPU | Pilot option (GPU or separate container) |

Checks on every cutout (code): foreground area 5 to 90 percent of the frame, single dominant connected component (or the user taps the product), no alpha holes inside the product bbox. Vision GPT confirms "is the whole product included (lid, handle, label)?" on the overlay preview. The user can tap to fix in the PWA (tap-to-include point prompt is a stretch).

### 2.5 Guardian `product_fidelity` checks

Evaluation order stays code, text, vision. Thresholds are **starting values** to calibrate on about 20 real pairs on day 1.

| Check | Method | Pass (initial) |
|---|---|---|
| Placement known | We placed the product, so the bbox is known; if Mode C, locate with vision GPT bbox then refine by template match | bbox found |
| Perceptual hash | `imagehash.phash` on the product crop vs original cutout (both on neutral bg, same size) | Hamming <= 8 of 64 |
| Structural similarity | SSIM (scikit-image) on the masked product region, grayscale | >= 0.90 (composited), >= 0.80 (model-rendered) |
| Color drift | Mean CIEDE2000 over product pixels | <= 4 |
| Label text | OCR (same vision GPT call) of label vs `products[].label_text` | exact match after normalization |
| Semantic "same product" | Vision GPT sees original + candidate crop: same shape, count, label, color? returns score 0 to 5 + issues | >= 4 |
| Optional embedding | Azure Vision multimodal embeddings (4.0, Sweden Central; Image Analysis 4.0 retires 2028-09-25) cosine on crops | >= 0.9 (calibrate) |

```python
import imagehash, numpy as np
from skimage.metrics import structural_similarity as ssim
def fidelity(orig_crop, cand_crop, alpha) -> dict:
    h = imagehash.phash(orig_crop) - imagehash.phash(cand_crop)
    a = np.asarray(alpha) > 128
    g1, g2 = (np.asarray(x.convert("L"), dtype=float) for x in (orig_crop, cand_crop))
    s = ssim(g1 * a, g2 * a, data_range=255)
    return {"phash_dist": int(h), "ssim": float(s)}
```

Any hard fail on PROD-01 gives a structured finding (`target_agent: composer`, `fix_hint: "composite_back"`) so the next loop is a **code fix, not a new image call**. That also saves credits.

---

## 3. Marketplace and social channel rules pack

> **Update 2026-09-29:** superseded by [09-channel-image-specs](../business/09-channel-image-specs.md) (32 verified or tagged `channel_packs`). Changes: keep AI provenance metadata on export (strip only GPS/camera EXIF), Instagram feed default 4:5 1080x1350, food-delivery packs are real-photo-only (no generation). The table below is kept for history.

Packs are versioned YAML in the `rules_packs` container, consumed by the Composer and by the existing MCP tool `validate_channel_spec` (doc 15). Numbers marked UNVERIFIED come from secondary sources because the official seller-centre pages require login or JS rendering; confirm in each Seller Centre on day 0.

| Channel / slot | Output we produce | Ratio | Limits we enforce | Content rule | Verification |
|---|---|---|---|---|---|
| Shopee main + gallery | 1200x1200 JPEG | 1:1 (3:4 also accepted per secondary sources) | min 500x500, <= 2 MB, JPG/PNG, up to 9 images | product fills ~70 to 90 percent; minimal text on main | **UNVERIFIED** (Shopee Seller Education Hub [article 16726](https://seller.shopee.co.id/edu/article/16726) is JS-gated) |
| Tokopedia product | 1200x1200 JPEG | 1:1 | min 300x300, <= 5 MB (older sources: 10 MB), JPG/PNG | plain background recommended | **UNVERIFIED**; Tokopedia now operates with TikTok Shop, specs may converge |
| TikTok Shop main | 1200x1200 JPEG | 1:1 (non-square auto-cropped) | min 600x600 per seller guides (API: 300x300 main), <= 5 MB UI, JPG/PNG, up to 9 | white/neutral background, **no text, stickers, watermarks** on main | **UNVERIFIED** ([Partner Center](https://partner.tiktokshop.com/docv2/page/upload-product-image) needs login) |
| Instagram feed (API publish) | 1080x1350 JPEG (4:5), also 1080x1080 | 4:5 to 1.91:1 | **JPEG only, <= 8 MB, width 320 to 1440, sRGB** | text allowed | **Verified** ([Meta IG Graph API media](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media)) |
| Instagram story / reel cover | 1080x1920 JPEG | 9:16 | JPEG, <= 8 MB (cover) | keep text out of top/bottom ~250 px (same as bank pack) | Cover spec verified (same page); safe zone is common practice |
| WhatsApp message / Status image | 1080x1920 or 1080x1080 | any | **JPEG/PNG <= 5 MB, 8-bit RGB/RGBA** | n/a | **Verified** for Cloud API media ([Meta WhatsApp media](https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media)) |
| WhatsApp Business catalog | 1200x1200 JPEG | 1:1 | min 500x500 recommended, <= 5 MB | product-only | **UNVERIFIED** (Meta Commerce help page JS-gated) |

```yaml
pack: channel/marketplace-id
version: 1
verified: false          # flip per slot after Seller Centre check
slots:
  shopee_main:     {size: [1200, 1200], format: jpeg, max_bytes: 2000000, product_fill: [0.70, 0.90], overlay_text: minimal}
  tokopedia_main:  {size: [1200, 1200], format: jpeg, max_bytes: 5000000, product_fill: [0.70, 0.90], overlay_text: none}
  tiktokshop_main: {size: [1200, 1200], format: jpeg, max_bytes: 5000000, background: white_or_neutral, overlay_text: none}
defaults: {color_space: sRGB, strip_exif: gps_and_camera_only, keep_ai_provenance: true, jpeg_quality_search: [90, 60]}   # binary-search quality to fit max_bytes
```

Notes: `gpt-image-2` cannot output WEBP on Azure and marketplaces prefer JPEG, so the Composer always exports JPEG with a quality search to fit `max_bytes`. Main marketplace images use **Mode A** (no model call, no text), which also sidesteps "no overlay" rules.

---

## 4. UMKM UX

### 4.1 Mobile-first PWA (Next.js, Bahasa Indonesia first)

- Next.js App Router has an official PWA guide (web app manifest via `app/manifest.ts`, service worker, install prompt). Add to Home Screen gives an app icon without an app store. ([Next.js PWA guide](https://nextjs.org/docs/app/guides/progressive-web-apps))
- Camera: `<input type="file" accept="image/*" capture="environment" multiple>`; `capture` opens the rear camera on mobile. Note `multiple` and `capture` together behave differently per browser; offer "Ambil foto" and "Pilih dari galeri" as two buttons. ([MDN capture](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture))
- Client-side downscale to 2048 px long edge and JPEG before upload (saves mobile data on 4G); upload directly to Blob with a short-lived user-delegation SAS issued by `api`; handle HEIC server-side too.
- Flow (4 screens): 1) Upload logo + products, 2) Kit card review ("Warna, Huruf, Gaya bicara"), 3) Pick a goal (Promo, Produk baru, Hari besar: Lebaran, 17-an, Harbolnas 12.12) + channels, 4) Results grid with progress over SSE (reuse doc 17 resumable SSE), "Unduh semua" and "Bagikan".
- i18n: `id` default, `en` toggle; copy and UI strings in Bahasa first; numbers `Rp25.000`.
- Performance budget: first load < 200 KB JS, works on mid-range Android; skeletons during the 10 to 60 s generation.

### 4.2 WhatsApp entry point: recommendation

| Option | Status | Verdict |
|---|---|---|
| ACS Advanced Messaging (WhatsApp): receive photos via Event Grid `AdvancedMessageReceived`, download media, reply with images | Works today, but **RETIRING 2028-09-30**; **no new customer sign-ups from 2026-10-23**; needs Meta Business account, Facebook account, a number not already on WhatsApp Business, and new ACS phone numbers are closed to new customers (bring your own). Business-initiated messages need approved templates; free-form replies only in the 24 h window. Fees: USD 0.005 per inbound/outbound message + Meta fees. ([overview](https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/whatsapp-overview), [register](https://learn.microsoft.com/azure/communication-services/quickstarts/advanced-messaging/whatsapp/connect-whatsapp-business-account), [pricing](https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/pricing), [templates](https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/template-messages), [retirement](https://aka.ms/acs-retirement-and-breaking-changes-guide)) | **Do not build** (a retiring dependency is a bad judging story) |
| Microsoft-suggested alternatives: Dynamics 365 Contact Center, or Marketplace partners (Infobip, Telesign) | Supported paths per the retirement guide | Pilot option only |
| **Web Share API with files** from the PWA (`navigator.share({files})`) to WhatsApp chats/Status, plus `wa.me` deep link for text | No backend, no Meta approval | **Hackathon choice** ([MDN share](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/share)) |

If the team still wants a WhatsApp demo, it must create the ACS resource and connect the WhatsApp Business Account **before 2026-10-23**, and present it as "legacy path, migrating to partner". Recommendation stays: skip.

---

## 5. Cost controls (UMKM tier)

### 5.1 Unit cost (estimates, measure `usage` on every call)

`gpt-image-2` Azure prices were not in the Retail Prices API on 2026-09-29 (doc 10). OpenAI list prices for `gpt-image-2` output at 1024x1024: **low USD 0.006, medium 0.053, high 0.211**; 1024x1536: 0.005 / 0.041 / 0.165. Edits add input image tokens, and `gpt-image-2` always uses high-fidelity input processing, so each input image costs more than on older models. Each streamed partial image adds 100 output tokens.

| Step | Setting | Est. USD |
|---|---|---|
| Brand kit (once per version) | 2 GPT calls (vision + structured) | 0.01 to 0.03 |
| Marketplace main (Mode A) | code only | ~0 |
| Preview scene | `gpt-image-2` `low`, 9:16, 1 partial | ~0.006 + input |
| Final master scene | `medium`, 1088x1920, 0 or 1 partial | ~0.04 to 0.06 + input |
| Crops 1:1 and 4:5 | code | ~0 |
| Guardian | code first; 1 small vision GPT call per candidate | ~0.002 each |
| **3-format campaign pack incl. 1 refine** | | **~0.06 to 0.15** (about Rp1.000 to Rp2.500, FX not verified) |

### 5.2 Levers

1. **One master, many crops.** Generate a single 9:16 master with the product in the central safe zone, derive 4:5 and 1:1 by crop. One image call instead of three.
2. **Quality ladder:** `low` for previews and loops, `medium` only for the chosen final; `high` disabled for UMKM.
3. **Refine loop max 2** for UMKM (enterprise keeps 3), and prefer **code fixes** (composite-back, re-crop, re-layout text) over new image calls.
4. **Cache:** key = sha256(product cutout pHash + kit version + scene prompt + size + quality + model). Reuse identical results; also cache scene backgrounds per brand ("scene library renders") and re-composite different products onto them.
5. **Prompt caching:** keep the kit/rubric prefix stable so cached text input pricing applies on GPT calls.
6. **`n=1` always**; show 2 options only if the user asks ("Coba lagi" costs a credit).
7. **Streaming partials:** `partial_images=1` for UMKM (each partial is +100 tokens).

### 5.3 Credits and rate limits

- `usage_ledger` container (pk `/tenantId`): monthly credit balance per tenant. Price list in credits: kit = 0, preview = 1, final = 4, refine by code = 0, refine by model = 1 or 4.
- **Reserve at admission, settle at completion:** `POST /campaigns` reserves the estimated credits with an ETag-conditioned patch; failure returns 402 with a friendly Bahasa message. Settle to actual `usage` tokens at the end; refund on safety block or system error.
- **Per-tenant limits** (in `api`): 1 active job per UMKM tenant, 10 image calls per hour, 30 per day on the free plan. Enterprise: per-team limits from tenant config.
- **Global limiter** in front of the model: a weighted fair queue across tenants feeding the existing semaphore (doc 18: max 2 in flight against 5 images/min). Enterprise jobs get priority weight; UMKM previews can be delayed with an SSE `status.waiting_quota` event.
- Pilot option: Azure API Management AI gateway with `llm-token-limit` keyed by tenant ([policy](https://learn.microsoft.com/azure/api-management/llm-token-limit-policy)). Whether token-limit policies meter image generation correctly is **UNVERIFIED**; keep the in-app limiter as the source of truth.

---

## 6. Multi-tenant design (two tiers)

### 6.1 Entities

| Entity | Key fields | Notes |
|---|---|---|
| `Tenant` | `tenantId`, `tier` (umkm, enterprise), `plan`, `locale`, `dataRegion`, `limits`, `credits` | UMKM tenant = one business; enterprise tenant = one company |
| `Brand` | `tenantId`, `brandId`, `kitVersion`, `rubric`, `profile`, `rulesPacks[]`, `status` | Enterprise may have many brands (sub-brands) |
| `RulesPack` | `packId`, `scope` (global, tier, category, tenant), `type` (channel, regulatory, category, brand), `version`, `verified` | Resolved at job start: global -> tier -> category -> tenant -> brand, later wins; snapshot stored on the job |
| `Campaign` / `Job` / `Event` | `tenantId`, `brandId`, `campaignId`, `seq` | Existing doc 17 job pattern |
| `Asset` | `tenantId`, `brandId`, `assetId`, blob paths, Guardian verdict, lineage | Existing `save_asset` MCP contract gains `tenant_id` |

### 6.2 Isolation per store

| Store | UMKM (many small tenants) | Enterprise (few large tenants) | Enforcement |
|---|---|---|---|
| Cosmos DB | Shared containers, partition key per tenant; for `assets`/`events` use **hierarchical keys** `/tenantId, /brandId, /id` to avoid the 20 GB logical partition limit ([hierarchical PK](https://learn.microsoft.com/azure/cosmos-db/hierarchical-partition-keys), [multitenancy guide](https://learn.microsoft.com/azure/architecture/guide/multitenant/service/cosmos-db)) | Same containers for the hackathon; pilot: container or account per tenant for noisy-neighbor and key isolation | Repository layer requires `tenantId` on every query; no cross-partition queries from user paths |
| Blob Storage | One `umkm` container, prefix `/{tenantId}/{brandId}/...` | Container per tenant (`ent-{tenantId}`) so RBAC/ABAC can scope by container ([storage multitenancy](https://learn.microsoft.com/azure/architecture/guide/multitenant/service/storage)) | `api` issues short-lived per-blob user-delegation SAS only after a tenant check |
| AI Search (`jagarupa-assets`, doc 14) | Shared index + filterable `tenant_id` field, filter injected server-side ([security filters](https://learn.microsoft.com/azure/search/search-security-trimming-for-azure-search), [SaaS patterns](https://learn.microsoft.com/azure/search/search-modeling-multitenant-saas-applications)) | Index per tenant (pilot) | MCP `find_similar_assets` takes `tenant_id` from the authenticated context, never from the model |
| Foundry IQ | One shared "UMKM playbook" KB (no tenant data) | KB per tenant over the tenant's brand book container (Basic: 15 KBs per service; S1: 50) | KB name resolved from tenant config |
| Content Safety / models | Shared deployments; `user` param = `tenantId:jobId` | Same; dedicated deployment optional for SLA | Per-tenant limiter (section 5.3) |

Rules: tenant id comes **only** from the auth token (never from the request body or an LLM tool argument); MCP tools get it through the server-side context (doc 15). Log `tenant.id` and `tenant.tier` as span attributes (doc 16) so cost and Guardian pass rates can be split per tier.

Identity: hackathon uses a demo login per tier. Pilot: Microsoft Entra ID (workforce) for enterprise, Microsoft Entra External ID for UMKM (email OTP or Google); phone-number sign-in availability for Indonesia is **UNVERIFIED**.

Data residency: models run in East US 2 / East US (Global Standard), and the AI Search index runs in Sweden Central, while originals, final assets, Cosmos records and logs stay in Indonesia Central (see [21-region-placement](21-region-placement.md)). UMKM photos are therefore processed outside Indonesia. For a real launch, add consent text aligned with Indonesia's personal data protection law (UU PDP No. 27/2022) and avoid storing customer faces; flag in the pilot plan.

---

## 7. Architecture (both tiers, one engine)

```text
 UMKM (phone, PWA, Bahasa)                         Enterprise / bank (desktop)
 logo + 3..10 product photos + 5 Q                 brief + brand book PDF (once)
        |                                                   |
        v                                                   v
 +---------------------------------------------------------------------------------+
 | web (Next.js PWA, ACA)  onboarding | kit card | campaign | results | share      |
 +------------------------------|--------------------------------------------------+
                                | REST + resumable SSE, tenant from auth token
 +------------------------------v--------------------------------------------------+
 | api (FastAPI + Agent Framework, ACA)                                             |
 |  tenant resolver -> credits/rate limiter -> job queue (fair, weighted by tier)   |
 |                                                                                  |
 |  [Auto Brand Kit wf] (UMKM)            [Brand Book ingest] (enterprise, doc 11)  |
 |   ingest > segment/logo/palette/        PDF -> Blob -> Foundry IQ KB             |
 |   photo_analyst > synthesize > HITL     + curated rubric YAML                    |
 |            \                                   /                                 |
 |             v                                 v                                  |
 |        Brand { profile, rubric (same shape), rules_packs[] }  <- Cosmos brands   |
 |                              |                                                   |
 |  CAMPAIGN ENGINE (shared, tier-agnostic)                                         |
 |  brief -> brand_knowledge -> art_director -> brand_guardian --loop<=3 (UMKM<=2)--+
 |           (kit read |       (image engine   (code: pHash/SSIM/palette/size,      |
 |            FoundryIQ)        edit + mask,    text: banned terms,                 |
 |                              composite-back) vision: rubric)                     |
 |                                   -> copywriter (ID/EN) -> composer (Pillow,     |
 |                                      fonts whitelist, channel packs, JPEG fit)   |
 |  segmenter (rembg/BiRefNet, CPU, in-process)                                     |
 +-----|-----------|-------------|--------------|--------------|-------------------+
       v           v             v              v              v
  Foundry res.   Content      MCP server      Cosmos DB      Blob Storage
  image engines, Safety       (ACA, doc 15)   tenants,brands, umkm/{tenant}/...,
  GPT-6 vision   (image+text) save_asset,     rules_packs,    ent-{tenant}/...,
  embeddings                  validate_       jobs/events,    brandbook.md,
       |                      channel_spec,   usage_ledger    raw + composed
       v                      find_similar
  AI Search: jagarupa-assets (tenant_id filter) + Foundry IQ KBs
             (enterprise KB per tenant, shared UMKM playbook KB)
```

---

## Decisions and open questions

Decisions (proposed):

- **D1** Tier-agnostic engine: every brand resolves to `{profile, rubric, rules_packs}`; rubric keeps the brand-book-spec section 12 shape; tier differences are data (criteria weights, hard gates, packs).
- **D2** Palette, contrast, fidelity, sizes are computed in code; LLMs name, classify, and judge. GPT may not introduce hex values or fonts outside the whitelist.
- **D3** UMKM kit lives in Cosmos (versioned) + `brandbook.md` in Blob. No per-UMKM Foundry IQ KB; one shared UMKM playbook KB as a stretch.
- **D4** Product fidelity via segment, masked scene edit, **composite-back**, and a `product_fidelity` criterion + PROD-01/02 hard gates. No `input_fidelity` parameter on `gpt-image-2`.
- **D5** Segmentation with rembg (BiRefNet/ISNet model) in the `api` container; Azure Vision background removal is retired.
- **D6** Marketplace main images use Mode A (no model call); lifestyle images use one 9:16 master + crops.
- **D7** No ACS WhatsApp; share via Web Share API. Revisit partner CPaaS for a pilot.
- **D8** UMKM: `low`/`medium` only, refine max 2, per-tenant credits reserved at admission, weighted fair queue in front of the image quota.

Open questions:

- Q1 Does the Azure `gpt-image-2` edit endpoint reject `input_fidelity`, and does it honor masks as well as OpenAI's? (Day-0 spike, 10 min.)
- Q2 Is `gpt-image-2.5-sunburst` deployable in Sweden Central yet, and is it measurably better at product preservation? If yes, use it for Mode B finals.
- Q3 Real Azure price per `gpt-image-2` edit with 2 to 4 input images (input tokens at high fidelity).
- Q4 Official Shopee, Tokopedia, TikTok Shop, WhatsApp catalog specs (someone with a seller account screenshots the upload rules).
- Q5 Fidelity thresholds (pHash, SSIM, delta E) calibrated on 20 real UMKM photos, including shiny and transparent packaging.
- Q6 Does composite-back look natural enough for judges, or do we prefer model-rendered products when they pass fidelity?
- Q7 Halal logo and BPOM/PIRT claim rules for the category pack: legal read needed.
- Q8 Rembg CPU latency on a 1 vCPU ACA replica; is a separate segmenter container needed?

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Model alters the product (label text, shape, color) despite mask | UMKM trust lost instantly; "that is not my product" | Composite-back, PROD-01 hard gate, label OCR check, show before/after in UI |
| Composite looks pasted (lighting mismatch, halo edges) | Low perceived quality | Feathered alpha, keep model shadow, soft-light scene prompts, Guardian `imagery_style` check, fallback to model render when it passes fidelity |
| Bad phone photos (blur, clutter, low light) break segmentation and palette | Wrong kit, poor outputs | Quality gate at ingest with Bahasa tips, tap-to-fix, "use Mode A only" fallback |
| Marketplace specs wrong (UNVERIFIED) | Rejected uploads | Verify in Seller Centre; conservative defaults (1:1, 1200 px, < 2 MB, no text on main) |
| ACS WhatsApp retirement / sign-up freeze (2026-10-23) | Dead feature, poor story | Not in scope; Web Share API |
| Cost overrun from free-tier abuse | Budget burn during demo/pilot | Credits reserved at admission, per-tenant limits, `high` disabled, caching |
| Shared 5 images/min quota starved by one tenant | Demo stalls | Weighted fair queue, 1 active job per UMKM tenant, quota increase (doc 18 S10) |
| Tenant data leak via LLM tool arguments or search filters | Serious privacy incident | Tenant id only from auth context; server-side filters; per-blob SAS; tests for cross-tenant access |
| Data leaves Indonesia (Global Standard, Sweden Central) | UU PDP concerns for a real launch | Consent text, minimize personal data, revisit regions when image models reach Asia |
| Logo "improved" by a model or wrong trademark handling | Legal and trust risk | Never regenerate logos; wordmark fallback only |
| Font licensing | Legal risk | OFL-only whitelist bundled in the Composer image |
| Category claim rules (halal, health) wrong | Regulatory exposure for sellers | Treat as UNVERIFIED placeholders, conservative BLOCKERs, legal review before pilot |

## Sources

Microsoft Learn (accessed 2026-09-29):

- Image generation how-to (models table, edit API, input fidelity, mask, transparency, quotas): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- Background removal (retired 2025-03-31): https://learn.microsoft.com/azure/ai-services/computer-vision/how-to/background-removal
- ACS retirement and breaking changes guide (Advanced Messaging WhatsApp retiring 2028-09-30, sign-up freeze 2026-10-23): https://aka.ms/acs-retirement-and-breaking-changes-guide
- ACS Advanced Messaging for WhatsApp overview: https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/whatsapp-overview
- Register WhatsApp Business Account: https://learn.microsoft.com/azure/communication-services/quickstarts/advanced-messaging/whatsapp/connect-whatsapp-business-account
- Download WhatsApp media: https://learn.microsoft.com/azure/communication-services/quickstarts/advanced-messaging/whatsapp/download-media
- Advanced Messaging pricing: https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/pricing
- WhatsApp template messages (24 h window): https://learn.microsoft.com/azure/communication-services/concepts/advanced-messaging/whatsapp/template-messages
- ACS data residency: https://learn.microsoft.com/azure/communication-services/concepts/privacy
- Azure AI Search limits (knowledge bases per tier): https://learn.microsoft.com/azure/search/search-limits-quotas-capacity
- Multitenant SaaS patterns for Azure AI Search: https://learn.microsoft.com/azure/search/search-modeling-multitenant-saas-applications
- Security filters for trimming results: https://learn.microsoft.com/azure/search/search-security-trimming-for-azure-search
- Hierarchical partition keys: https://learn.microsoft.com/azure/cosmos-db/hierarchical-partition-keys
- Multitenancy and Azure Cosmos DB: https://learn.microsoft.com/azure/architecture/guide/multitenant/service/cosmos-db
- Multitenancy and Azure Storage: https://learn.microsoft.com/azure/architecture/guide/multitenant/service/storage
- API Management `llm-token-limit` policy: https://learn.microsoft.com/azure/api-management/llm-token-limit-policy

Other official docs:

- OpenAI image generation guide (gpt-image-2 input fidelity, mask behavior, prices, transparency): https://developers.openai.com/api/docs/guides/image-generation
- Meta Instagram Graph API media (image spec: JPEG, 8 MB, 4:5 to 1.91:1, width 320 to 1440): https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media
- Meta WhatsApp Cloud API media (JPEG/PNG 5 MB): https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
- Next.js PWA guide: https://nextjs.org/docs/app/guides/progressive-web-apps
- MDN `capture` attribute: https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture
- MDN `navigator.share()`: https://developer.mozilla.org/en-US/docs/Web/API/Navigator/share
- color-thief-py: https://github.com/fengsp/color-thief-py
- rembg: https://github.com/danielgatis/rembg
- Florence-2: https://huggingface.co/microsoft/Florence-2-large

Unverified marketplace sources (official pages login/JS-gated; secondary guides used for numbers):

- Shopee Seller Education Hub, product upload: https://seller.shopee.co.id/edu/article/16726
- TikTok Shop Partner Center, upload product image: https://partner.tiktokshop.com/docv2/page/upload-product-image
- Secondary: https://fernpix.com/guides/shopee-product-photo-size-requirements, https://pintarjualan.id/ukuran-foto-produk-shopee-tokopedia/, https://lighterimage.com/guides/tiktok-shop-image-optimization.html

Internal: docs 10 to 18 in this folder; `research/assets/brand-book-spec.md` section 12.

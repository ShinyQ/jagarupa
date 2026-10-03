# 20. Anti AI slop: making JagaRupa output look crafted, local and real

> Scope: how JagaRupa (Art Director on `gpt-image-2`, Brand Guardian vision critic, Copywriter, Pillow Composer, Smart Asset Library) avoids output that people instantly read as "AI slop". Covers a taxonomy of tells, prevention mapped to our pipeline, a machine-readable "Slop Detector" rubric extension for the Guardian, an evaluation plan, and UI guidance for the Next.js app. Researched 2026-09-29. Builds on [10-foundry-image-models.md](10-foundry-image-models.md), [14-multimodal-rag.md](14-multimodal-rag.md), [16-eval-and-observability.md](16-eval-and-observability.md) and [../assets/brand-book-spec.md](../assets/brand-book-spec.md). Claims marked **UNVERIFIED** come from secondary sources or our own reasoning and need a day-0 check. All numeric thresholds are **initial guesses to calibrate**, not validated values.

> **Update 2026-09-29:** Slop Detector vision checks run two-stage: first pass on `chat` (`gpt-6-luna`) every iteration, escalation to `vision-judge` (`gpt-6-sol`) only for borderline scores. Art Director output now comes from the **user-selected image engine** (default `gpt-image-2`; `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash` **PREVIEW**; enterprise `gpt-image-2.5-sunburst`), so slop thresholds need per-engine calibration, and the blind A/B/C baseline stays raw `gpt-image-2`. FLUX has no built-in content filter, so its outputs pass Content Safety before any Slop check. See [22-model-selection](22-model-selection.md).

## TL;DR

- "Slop" is now a mainstream word: Merriam-Webster's 2025 Word of the Year, defined as "digital content of low quality that is produced usually in quantity by means of artificial intelligence." Consumers notice: NIQ's 2024 neuroscience study found AI ads are recognized and described as "annoying", "boring" and "confusing", with a risk to brand equity; Coca-Cola's 2024 AI holiday ad was widely called "soulless" and "uncanny".
- Root cause for image, copy and UI slop is the same: models regress to the statistical mean ("distributional convergence" in Anthropic's words, "regression to the mean" in Wikipedia's AI-writing guide). The fix is the same too: **inject specifics the model cannot invent** (real product photos, real Indonesian context, a named photo style, real product facts, human taste).
- Our strongest levers, in order: (1) **compose from the user's real library photos** and lock product pixels; (2) a **structured shot spec + per-brand photo style presets** instead of free prompts; (3) **no model-rendered text**, ever; (4) **style references** from approved assets; (5) **deterministic post-processing** (brand LUT, grain, vignette, restrained sharpening, matched shadows); (6) **copy rules** (banned phrases in EN and ID, register presets, fact-first); (7) **human pick 1 of 4** with reason-tagged feedback.
- Add a **Slop Detector** to the Brand Guardian: cheap code checks first (colorfulness, saturation clipping, teal-orange split, skin texture proxy, noise floor, OCR gibberish via Azure Vision Read, duplicate detection via embeddings and pHash, product fidelity), then vision checks (skin, hands, lighting physics, Indonesian authenticity, stock staging), then text checks. Many findings are **fixed in post by the Composer** without spending one of the 3 refine loops.
- Prove it with a **blind A/B** against raw `gpt-image-2` and a Canva baseline, a **"would you post this?" rate**, and a **slop score trend** on the dashboard.

## Status flags (as of 2026-09-29)

| Item | Status | Note |
|---|---|---|
| `gpt-image-2` multi-image edit | GA | Up to 16 input images on Azure (Learn). A secondary guide says 4 for OpenAI; trust Learn, test on day 0. |
| `input_fidelity` on `gpt-image-2` | **CONFLICT** | OpenAI cookbook table: "Disabled ... output is already high fidelity by default", yet later cookbook examples pass `input_fidelity="high"` to `gpt-image-2`. Learn only says it is unsupported on `gpt-image-1-mini`. Do not depend on it; test whether the param is accepted or ignored. |
| Transparent background on `gpt-image-2` | **PREVIEW** (OpenAI cookbook) | Doc 10 flagged it unverified on Azure. Useful for product cutouts. |
| Azure Vision Image Analysis 4.0 Read (OCR) | GA, **RETIRING 2028-09-25** (per doc 14) | Sync API, word-level confidence, Indonesian listed as supported OCR language. Region availability vs Sweden Central: verify. |
| Azure Vision multimodal embeddings | Retiring with Image Analysis | Doc 14 recommends Cohere Embed v4 for image vectors. Either works for duplicate detection. |
| Azure Face API | **ACCESS APPROVAL** for identification features | We do not need identity. Use local face detection (OpenCV YuNet or similar) for skin-patch crops only. |

## 1. Taxonomy of AI slop

### 1.1 Images

| # | Tell | What it looks like | Why it happens / source | Our risk |
|---|---|---|---|---|
| I1 | Plastic, waxy skin | Poreless, uniform, glossy skin; over-luminous eyes and teeth | Training data skews to retouched, idealized imagery (lifehackedai "plastic skin"; OpenAI cookbook explicitly asks for "pores, wrinkles ... no heavy retouching" to counter it) | High for bank lifestyle shots |
| I2 | Over-smooth HDR | Every shadow lifted, every highlight held, halo edges, "too clean" | Mimics tone-mapped HDR photography; no sensor noise (imagera, artsflick guides) | High |
| I3 | Over-saturation | Candy colors, neon greens, glowing food | Models optimize for "vibrant" (plastic-skin commentary; our brand book already forbids neon green/magenta) | High for UMKM food |
| I4 | Teal-orange grading | Orange skin against teal shadows, "movie poster" look | Over-represented cinematic grade in training data (Hailuo teal-orange explainer) | Medium |
| I5 | Generic centered composition | Subject dead center, symmetric, eye-level, nothing cropped | Mean of stock composition; "templated poses" (emergentmind summary) | High; also kills text space |
| I6 | Fake bokeh | Cardboard-cutout separation, blur that ignores depth, halos around hair | Simulated depth of field without optics (opticflux, wedetect guides) | Medium |
| I7 | Gibberish text | Pseudo-letters on signs, packaging, phone screens | Incidental text is not "spelled" (opticflux, helpedbyanerd); worse in Bahasa (Learn transparency note, doc 10) | High, and a hard gate for banks |
| I8 | Warped hands and products | Extra fingers, melted grips, logo on a product that changes shape, bottle with two necks | Geometry synthesized, not modeled (artsflick, wedetect) | **Critical for UMKM**: a warped product is false advertising |
| I9 | The "AI face" | Same symmetric, model-pretty face across a batch; narrow ethnic stereotypes | Racial homogenization in text-to-image models (arXiv 2402.01002) | High: our cast must look Indonesian and varied |
| I10 | Impossible light and shadow | Shadows in two directions, product with no contact shadow, rim light with no source | Plausible patterns, not physics (opticflux) | High for composites from library photos |
| I11 | Sterile stock vibe | Everyone smiling at camera, spotless kitchen, thumbs up, "diverse team high-five" | Stock-heavy training data; cookbook warns "professional studio", "perfect lighting" produce "bland, staged results" (cuty.ai summary of cookbook) | High |
| I12 | Western default setting | Scandinavian kitchen, maple wood, European cafe, snow, suburban lawn | Western-centric data; default outputs for "person" skew Western (arXiv 2402.01002) | **Critical**: our audience is Indonesian |
| I13 | Over-detailed clutter | Every surface filled with props, particles, light rays, lens flare | "Quality" words push detail density; no editorial restraint | Medium; kills negative space for headline |
| I14 | Banal "digital wallpaper" | Technically clean, emotionally empty | Prof. Jonathan Gilmore's "incredibly banal, realistic style" (Ohio University, 2026) | High |

### 1.2 Copy

| # | Tell | Examples | Source |
|---|---|---|---|
| C1 | LLM-favorite vocabulary | delve, elevate, tapestry, intricate, underscore, meticulous, boast, seamless, unleash, unlock | Juzek and Ward, COLING 2025 ("Why does ChatGPT 'delve' so much?"); Kobak et al. excess-vocabulary study (arXiv 2406.07016) |
| C2 | Puffery and significance inflation | "stands as a testament", "a pivotal moment", "in today's fast-paced world", "evolving landscape" | Wikipedia: Signs of AI writing |
| C3 | Trailing "-ing" pseudo-analysis | "..., ensuring quality for every family", "..., fostering community" | Wikipedia: Signs of AI writing |
| C4 | Generic superlatives replacing facts | "premium quality", "the best taste", "unmatched" | Wikipedia notes LLMs replace specific facts with generic positive claims; also banned for banks by our brand book (6.3) |
| C5 | Em dash overuse | Multiple long dashes per paragraph | Widely reported "ChatGPT hyphen" meme (Know Your Meme, Plagiarism Today). Weak signal alone, but audiences now read it as AI. |
| C6 | Emoji spam | 🚀✨🔥 at every line end | Common in AI captions (**UNVERIFIED** as a research finding; widely observed) |
| C7 | ID clichés | "Di era digital saat ini", "Tak hanya itu", "Mari kita menyelami", "tidak dapat dipungkiri", "krusial" | Tempo, IDN Times, howmanywords.app ID guides on ciri tulisan ChatGPT |
| C8 | Stiff formal Bahasa / translationese | "Apakah Anda lapar? Dapatkan potongan harga 50% ..." on a warung's Instagram | Indonesian UMKM copywriting guides: AI and machine translation default to baku register, which feels distant on social (superkilat, gubuku, Mas'oem University) |
| C9 | Symmetric, over-tidy structure | Hook, three benefits, CTA, hashtags; every variant identical in shape | ID guides above; Wikipedia |

### 1.3 UI (the JagaRupa app itself)

| # | Tell | Source |
|---|---|---|
| U1 | Purple gradients on white, Inter everywhere, minimal generic animation | Anthropic, "Improving frontend design through Skills" (2025-11-12): LLMs "almost always conform to Inter fonts, purple gradients on white backgrounds, and minimal animations" due to distributional convergence |
| U2 | Glassmorphism panels, gradient blobs, sparkle icons for "AI" | Community anti-slop guides (prg.sh, theadpharm) **UNVERIFIED** as research, widely observed |
| U3 | Identical rounded card grids (three features, three pricing tiers) | Anthropic blog lists "predictable layouts and component patterns", "cookie-cutter design" |
| U4 | Placeholder stock or AI illustrations instead of real product imagery | Our reasoning: in a tool that promises "not slop", AI-looking chrome undermines trust |
| U5 | Warm cream ground with a high-contrast serif display and a terracotta accent; near-black with one neon accent; broadsheet hairlines with tracked mono labels | Impeccable design calibration (2026): the looks AI-generated UIs converge on when the brief leaves the aesthetic free. JagaRupa (spec 017) keeps terracotta but uses white work surfaces, clay and teal as whole color blocks and a grotesk display, never cream plus serif |

## 2. Prevention techniques mapped to the pipeline

Stages: **Brief** (UI intake), **Library** (Smart Asset Library ingest), **AD** (Art Director prompt and call), **Guardian**, **Copy** (Copywriter), **Composer** (Pillow), **Human** (picker and feedback), **Eval**.

Effort: S (under 2 h), M (half day), L (over a day). Impact: H/M/L on perceived "not AI".

| # | Technique | Stage | How | Effort | Impact |
|---|---|---|---|---|---|
| 1 | Compose from real library photos | Library, AD | Product, store and prop photos from the user's library are passed as `image[]` refs (index-labeled per cookbook: "Image 1: product photo ... Image 2: store interior"). Prefer scene-around-real-product over text-to-image. | M | H |
| 2 | Product pixel lock | AD, Composer | Segment product from library photo (gpt-image-2 transparent cutout **PREVIEW**, or `rembg` locally). Either (a) masked edit that only paints outside the product, or (b) generate scene with product reference then **re-paste the real cutout** at the detected position with color match and contact shadow. Always (b) as a final safety net because mask adherence is not guaranteed (**UNVERIFIED** for gpt-image-2). | M | H |
| 3 | Product fidelity check | Guardian | Crop product bbox, compare to library cutout: embedding cosine, dominant color delta E, OCR of label text vs library OCR. Fail = hard gate. | M | H |
| 4 | Indonesian context pack | Brief, AD | Curated lists per brand/category: settings (warung, kios pasar, teras rumah tapak, dapur, kos, toko kelontong), props (cobek ulekan, daun pisang, besek bambu, piring enamel, gelas belimbing, tikar pandan, ubin teraso, motor bebek), light (tropical noon, overcast musim hujan, golden hour). Negative list: snow, fireplace, maple/Scandi wood, European cafe, suburban lawn, Western storefronts. | S | H |
| 5 | Structured shot spec instead of free prompt | AD | JSON shot spec (below) rendered into a fixed-order template: scene, subject, details, composition and camera, lighting, constraints, intended use. Matches the cookbook's recommended order and "skimmable template over clever syntax". | M | H |
| 6 | Per-brand photo style presets | Brief, AD | 4 to 6 named presets per brand (examples below) that fix lens, angle, light, surface, grade and LUT. User picks a preset, not adjectives. | S | H |
| 7 | Anti-stock prompt language | AD | Use "photorealistic candid photograph", "unposed", "real skin texture, pores", "worn materials", "subtle film grain", "natural color balance", "no glamorization, no heavy retouching" (all from the cookbook's natural photorealism example). Avoid "8K", "ultra detailed", "perfect lighting", "studio", "masterpiece". | S | H |
| 8 | Film/camera references for high-level look | AD | "Shot like a 35mm film photograph, 50mm lens" or "iPhone photo, natural window light". Cookbook: camera specs "may be interpreted loosely", so use them for look, not physics. For UMKM the honest "HP photo" look can beat glossy. | S | M |
| 9 | Negative space contract | AD, Composer | Shot spec reserves a text zone (e.g. top 30% or left third) as "calm, low-detail". Guardian code check: edge density in zone below threshold. | S | H |
| 10 | Style references from approved assets | Library, AD | Multimodal RAG (doc 14) retrieves top 2 approved brand images; prompt: "match palette, light and grain of Image 3; do not copy people, text or layout." | M | H |
| 11 | Never let the model render text | AD, Composer | Prompt: "no text, no letters, no logos, no signage, blank phone screen". Composer typesets with brand fonts on the 12-column grid. OCR gate on base image (REG-AI-03). | S | H |
| 12 | Brand LUT grade | Composer | Per-preset 3D LUT (`.cube`, 17 or 33 points) built toward the brand's warm grade; apply with numpy trilinear or `pillow-lut`. Also pulls saturation back into range. | M | H |
| 13 | Grain | Composer | Luminance-only Gaussian noise, sigma about 2 to 4 on 0..255 at 1080 px, applied **after** final resize, monochrome, slightly stronger in shadows. Check it survives IG/WhatsApp JPEG recompression; too fine = invisible, too strong = dirty. | S | M |
| 14 | Lens vignette and falloff | Composer | 8% to 15% radial darkening, feathered; skip on flat illustration presets. | S | L |
| 15 | Restrained sharpening | Composer | `UnsharpMask(radius=1, percent=40..80, threshold=3)` max once; never sharpen after grain. Guardian flags edge halos. | S | M |
| 16 | Physically plausible composites | Composer | For re-pasted products: Reinhard LAB color transfer toward scene, contact shadow (blurred ellipse, 30% to 50% opacity) plus cast shadow along the shot spec light direction, 1 px edge feather. | M | H |
| 17 | Deliberate small imperfection | AD, Composer | Prompt cues: "a few crumbs", "slightly uneven stack", "hand-written price tag out of focus" (tag gets masked/blurred if it has text). Do not add fake dust or scratches in post. | S | M |
| 18 | Composition rotation | AD | Round-robin composition rules per campaign: rule-of-thirds left, rule-of-thirds right, top-down flat lay, low angle, tight crop with cut-off edges, over-the-shoulder. Guardian tracks distribution. | S | M |
| 19 | Cast sampling, no real likeness | Brief, AD | Sample cast attributes from the brand-book diversity list (ethnicity, age 20 to 65, body type, hijab/non-hijab, attire) per image; never names of real people; prompt "fictional person, ordinary everyday look, not a model". Guardian checks within-batch face similarity. | S | H |
| 20 | Duplicate/sameness control | Guardian | Image embedding cosine and pHash vs last N brand outputs and within the batch of 4; too similar = regenerate with a different preset/composition. | M | M |
| 21 | Copy: banned-phrase lists EN and ID | Copy, Guardian | Deterministic regex list (section 3 YAML) in addition to brand-book `banned_terms`. | S | H |
| 22 | Copy: voice samples per brand | Brief, Copy | 5 to 10 real past captions from the seller (or bank's approved copy) as few-shot examples; ask for "same register, same sentence length". | S | H |
| 23 | Copy: register presets | Brief, Copy | `formal_bank` (Anda, baku, no emoji), `santai_umkm` (kak/kamu, particles like "ya", "kok", "nih", light code-mixing, 0 to 2 emoji), `gaul_muda` (optional, flagged for review). Write ID first, never translate from EN. | S | H |
| 24 | Copy: fact-first | Copy | Require at least 2 concrete facts from the brief (price, size, ingredient, origin, hours, location) per caption; adjectives only if they carry information ("pedas level 3", not "super nikmat"). | S | H |
| 25 | Copy: length and punctuation limits | Copy, Guardian | Caption under 60 words UMKM, under 25 words marketing copy for bank social (brand book), max 1 exclamation mark, 0 em dashes, hashtags 0 to 5. | S | M |
| 26 | Human pick 1 of 4 | Human | `n=4` (or 4 presets) per brief; user picks. Cheap taste signal and big perceived quality gain. Watch the 5 img/min quota (doc 10). | S | H |
| 27 | Reason-tagged feedback | Human, Library | Thumbs down chips: "terlalu AI", "warna norak", "produknya beda", "kurang lokal", "terlalu ramai", "teks nggak natural". Stored per brand; adjusts preset weights (simple bandit) and adds approved picks to style references. | M | H |
| 28 | Fix-in-post routing | Guardian, Composer | Findings tagged `fix: post` (grade, grain, saturation, vignette) are fixed deterministically without a model call; only `fix: regenerate` consumes one of the 3 loops. | S | H (cost and latency) |

### 2.1 Shot spec (Art Director output, validated with pydantic)

```json
{
  "intended_use": "Instagram feed ad for a home-made sambal seller",
  "preset": "pagi_di_warung",
  "scene": "small warung counter in Yogyakarta, morning, wooden table with visible wear, tiled wall slightly out of focus",
  "subject": {"type": "product", "library_asset_id": "prod_sambal_250g", "placement": "right third, lower half"},
  "people": null,
  "props": ["cobek ulekan with a little sambal", "daun pisang", "two red chilies", "enamel plate with rice"],
  "camera": {"angle": "45 degree high angle", "lens": "50mm", "framing": "medium close-up, edges cropped", "dof": "moderate, background recognizable"},
  "lighting": {"source": "window light from left", "time": "07:30", "quality": "soft, warm, one clear shadow direction"},
  "grade": {"lut": "brand_warm_v1", "saturation": "natural", "grain": "light"},
  "negative_space": {"zone": "top 30%", "rule": "calm, low detail, no objects"},
  "imperfections": ["a few sambal drips on the jar rim", "rice grains on the table"],
  "constraints": ["no text, letters, logos or signage", "do not change the product shape, label or color", "no Western kitchen elements", "no glamorization, no heavy retouching"]
}
```

Rendered prompt (order per the OpenAI cookbook: scene, subject, details, composition/camera, lighting, constraints, use):

```text
Photorealistic candid photograph for an Instagram feed ad of a small home-made sambal brand.
Scene: small warung counter in Yogyakarta in the morning; worn wooden table; tiled wall softly out of focus.
Image 1 is the product photo: place this exact jar in the right third, lower half. Preserve its shape, lid, label and color exactly.
Details: cobek ulekan with a little sambal, a piece of daun pisang, two red chilies, enamel plate with rice, a few rice grains on the table, small sambal drip on the jar rim.
Camera: 45 degree high angle, 50mm lens, medium close-up, edges cropped, moderate depth of field.
Lighting: soft warm window light from the left at 07:30, one consistent shadow direction, natural color balance, subtle film grain.
Keep the top 30% calm and low-detail for a headline added later.
No text, letters, logos, signage or watermarks. No Western kitchen elements. No glamorization, no heavy retouching.
```

### 2.2 Example photo style presets

| Preset | Look | Lens/angle | Light | Surface/props | Grade |
|---|---|---|---|---|---|
| `pagi_di_warung` | Honest morning warung | 50mm, 45 degree | Window, warm, soft | Worn wood, enamel, daun pisang | Warm, natural sat, light grain |
| `flatlay_pasar` | Market flat lay | Top-down, 35mm | Overcast daylight | Tampah, besek, woven rattan | Neutral, slightly muted |
| `teras_golden_hour` | Lifestyle on the terrace | 35mm, eye level | Golden hour backlight | Terrace tiles, plants, plastic chair | Warm highlights, lifted blacks |
| `hp_jujur` | Authentic phone photo | Phone wide, handheld tilt | Mixed daylight | Real counter, real clutter kept | Minimal grade, visible noise |
| `kertas_polos` | Clean catalog | 85mm, straight on | Hard sun, crisp shadow | Seamless paper in a brand color | Brand LUT, no vignette |
| `bank_hangat` (BNP) | Brand book 5.1 | 35 to 50mm | Warm daylight, soft shadows | Rumah tapak, kos, pasar | Warm with indigo accents |

## 3. Slop Detector rubric (Brand Guardian extension)

Design:

- Runs inside the Guardian in the brand-book order: **code, text, vision**. Code checks are cheap and deterministic, run on the **base image before Composer** (for OCR and texture) and on the **composed asset** (for grade and layout).
- Produces a `slop_score` 0..100 plus findings in the brand-book `output_schema` shape (`rule_id`, `severity`, `evidence`, `fix_hint`, `target_agent`), and each finding carries `fix: post | regenerate | rewrite`.
- Integration proposal: keep the BNP rubric weights unchanged; add `slop_score` as a **separate gate** (`< 60` FAIL, `60..74` refine, `>= 75` pass). Three slop checks are **hard gates** (text in base image, product fidelity, anatomical errors). Later, fold into an `authenticity` criterion if the team rebalances weights.
- Thresholds are placeholders. Calibrate on day 1 with ~30 real Indonesian UMKM phone photos (from our own library, with consent) vs ~30 raw `gpt-image-2` outputs; set each threshold at the best separation point and record it in the rubric `version`.

```yaml
rubric_extension:
  id: slop-detector
  version: "0.1.0"                     # thresholds uncalibrated
  extends: ["bnp-brand-guardian", "umkm-default"]
  effective_date: "2026-09-29"
  scoring:
    scale: {min: 0, max: 5}
    formula: "sum(weight * score / 5)"  # 0..100 = slop_score (higher = less sloppy)
    pass_threshold: 75
    refine_band: [60, 74]
    min_criterion_ratio: 0.6
  refine:
    max_loops: 3                        # shared with the brand rubric
    fix_routing:
      post: composer                    # deterministic fix, does not consume a loop
      regenerate: art_director
      rewrite: copywriter
  evaluation_order: [code, text, vision]
  run_on:
    base_image: [SLP-C07, SLP-C04, SLP-C06, SLP-C09]
    composed_asset: [SLP-C01, SLP-C02, SLP-C03, SLP-C05, SLP-C08, SLP-C10, SLP-C11, SLP-C12]

  hard_gates:
    - {id: SLP-G01, method: code, check: "no OCR text in base image (Azure Vision Read, any word with confidence >= 0.5 and length >= 2)", links: REG-AI-03, fix: regenerate}
    - {id: SLP-G02, method: code+vision, check: "product fidelity vs library asset (SLP-C09) passes", fix: post}
    - {id: SLP-G03, method: vision, check: "no anatomical errors on visible hands, faces, limbs (SLP-V02)", fix: regenerate}

  criteria:
    - id: texture_realism
      weight: 20
      method: [code, vision]
      checks: [SLP-C04, SLP-C06, SLP-V01]
      scoring_guide:
        5: "Real skin and material texture; natural noise floor"
        3: "Slightly smooth but acceptable after grain"
        0: "Waxy skin or plastic materials"
    - id: color_and_grade
      weight: 15
      method: [code]
      checks: [SLP-C01, SLP-C02, SLP-C03, SLP-C05]
      scoring_guide:
        5: "Natural saturation, brand LUT look, no HDR halos"
        3: "One metric out of range, fixed in post"
        0: "Candy colors, teal-orange, or heavy HDR after post"
    - id: light_and_physics
      weight: 15
      method: [vision, code]
      checks: [SLP-V03, SLP-V04, SLP-C12]
      scoring_guide:
        5: "One coherent light direction, grounded shadows, plausible depth of field"
        3: "Minor inconsistency a viewer would not notice"
        0: "Floating product, conflicting shadows, cutout bokeh"
    - id: composition_and_variety
      weight: 15
      method: [code, vision]
      checks: [SLP-C08, SLP-C10, SLP-C11, SLP-V07]
      scoring_guide:
        5: "Intentional, varied composition; clean text zone"
        3: "Centered or similar to recent outputs but usable"
        0: "Near duplicate or cluttered text zone"
    - id: local_authenticity
      weight: 15
      method: [vision]
      checks: [SLP-V05, SLP-V06, SLP-V08]
      scoring_guide:
        5: "Clearly Indonesian, candid, ordinary, believable"
        3: "Generic but not wrong"
        0: "Western default setting or staged stock vibe"
    - id: product_and_artifacts
      weight: 10
      method: [code, vision]
      checks: [SLP-C07, SLP-C09, SLP-V02, SLP-V09]
      scoring_guide:
        5: "Product identical to library asset, no artifacts"
        3: "Tiny artifact outside focus area"
        0: "Hard gate failure"
    - id: copy_voice
      weight: 10
      method: [text]
      checks: [SLP-T01, SLP-T02, SLP-T03, SLP-T04, SLP-T05, SLP-T06, SLP-T07, SLP-T08]
      scoring_guide:
        5: "Specific, natural register, sounds like the seller"
        3: "Correct but generic or slightly stiff"
        0: "Cliches, translationese, or emoji spam"

  checks:
    # ---------- code: image ----------
    - {id: SLP-C01, method: code, check: "colorfulness (Hasler and Suesstrunk 2003) of photo area", metric: "M = sqrt(sd_rg^2 + sd_yb^2) + 0.3*sqrt(mu_rg^2 + mu_yb^2)", threshold: "M <= 1.25 * median(M of brand approved refs); absolute warn if M > 82 ('highly colourful' band)", severity: MAJOR, fix: post, fix_hint: "apply brand LUT, reduce saturation 10-20%"}
    - {id: SLP-C02, method: code, check: "saturation clipping", metric: "pct pixels with HSV S > 0.85 and V > 0.5", threshold: "<= 6%", severity: MAJOR, fix: post}
    - {id: SLP-C03, method: code, check: "teal-orange split grade", metric: "share of shadow pixels (L* < 35) with hue 170-210 deg AND share of highlight/skin pixels (L* > 60) with hue 15-40 deg", threshold: "not both > 35%", severity: MINOR, fix: post, fix_hint: "neutralize shadows via LUT"}
    - {id: SLP-C04, method: code, check: "skin texture proxy", metric: "variance of Laplacian on face skin patches (local face detector, eyes/mouth masked), normalized by face height", threshold: ">= p10 of real-photo calibration set", severity: MAJOR, fix: regenerate, fix_hint: "add 'real skin texture, visible pores, no retouching'; grain alone does not fix waxy skin"}
    - {id: SLP-C05, method: code, check: "HDR / halo proxy", metric: "local contrast energy = mean(|L - GaussianBlur(L, r=25px)|) and overshoot ring detection at strong edges", threshold: "<= p90 of brand approved refs; no ring > 8 L* units", severity: MINOR, fix: post}
    - {id: SLP-C06, method: code, check: "noise floor (too clean)", metric: "fast noise sigma estimate (Immerkaer) on flat regions", threshold: "sigma >= 1.0 on 0..255 after Composer", severity: MINOR, fix: post, fix_hint: "add luminance grain sigma 2-4"}
    - {id: SLP-C07, method: code, check: "OCR gibberish / stray text", metric: "Azure Vision Image Analysis 4.0 Read on base image; on composed asset diff OCR tokens vs approved copy", threshold: "base: 0 words; composed: 0 tokens outside approved copy (fuzzy ratio < 0.85), excluding library product label regions", severity: BLOCKER, fix: regenerate, fix_hint: "masked edit to clear the region, or blur if it is background signage"}
    - {id: SLP-C08, method: code, check: "sameness", metric: "image embedding cosine (Cohere Embed v4 or Azure Vision vectorizeImage) and 64-bit pHash vs last 30 brand outputs and within batch", threshold: "cosine < 0.92 and pHash Hamming > 10", severity: MINOR, fix: regenerate, fix_hint: "switch composition rule or preset"}
    - {id: SLP-C09, method: code, check: "product fidelity", metric: "crop product bbox; embedding cosine vs library cutout; dominant color delta E 2000; label OCR fuzzy match vs library OCR", threshold: "cosine >= 0.85, delta E <= 6, label ratio >= 0.9", severity: BLOCKER, fix: post, fix_hint: "re-paste real cutout with color match and shadow"}
    - {id: SLP-C10, method: code, check: "dead-center composition", metric: "subject bbox centroid distance from canvas center / diagonal; plus share of centered outputs in last 20", threshold: "warn if distance < 0.05 and centered share > 50%", severity: MINOR, fix: regenerate}
    - {id: SLP-C11, method: code, check: "clutter in text zone", metric: "Canny edge density inside reserved negative-space zone", threshold: "<= 4% edge pixels (calibrate) and luminance std <= 18", severity: MAJOR, fix: regenerate, fix_hint: "masked edit: calm the reserved zone"}
    - {id: SLP-C12, method: code, check: "composite grounding", metric: "for re-pasted cutouts: contact shadow present (mean L* under object base lower than surroundings by >= 5) and LAB mean offset object vs scene <= 8", threshold: "both true", severity: MAJOR, fix: post}
    # ---------- text ----------
    - {id: SLP-T01, method: text, check: "banned slop phrases (lists below)", threshold: "0 hits", severity: MAJOR, fix: rewrite}
    - {id: SLP-T02, method: text, check: "em dash (U+2014) count", threshold: "0", severity: MINOR, fix: rewrite}
    - {id: SLP-T03, method: text, check: "emoji count by register", threshold: "formal_bank 0; santai_umkm <= 2; gaul_muda <= 3", severity: MINOR, fix: rewrite}
    - {id: SLP-T04, method: text, check: "exclamation marks and ALL CAPS words", threshold: "<= 1 and <= 1", severity: MINOR, fix: rewrite}
    - {id: SLP-T05, method: text, check: "specificity", metric: "count of concrete facts from brief (numbers, sizes, ingredients, places, hours) vs evaluative adjectives", threshold: "facts >= 2 and adjectives/facts <= 1.5", severity: MAJOR, fix: rewrite}
    - {id: SLP-T06, method: text, check: "register consistency", metric: "pronoun set (Anda vs kamu/kak) and baku vs non-baku markers match brand preset; no mixing", threshold: "100% consistent", severity: MAJOR, fix: rewrite}
    - {id: SLP-T07, method: text, check: "translationese judge (LLM, ID native persona)", metric: "'Apakah ini terdengar seperti terjemahan dari bahasa Inggris atau tulisan AI?' 1-5", threshold: ">= 4 natural", severity: MAJOR, fix: rewrite}
    - {id: SLP-T08, method: text, check: "variant repetition", metric: "max 3-gram Jaccard between caption variants and vs last 10 captions", threshold: "<= 0.35", severity: MINOR, fix: rewrite}
    # ---------- vision (GPT vision judge, JSON output with bbox evidence) ----------
    - {id: SLP-V01, method: vision, check: "skin and material realism: pores, fabric weave, wood grain, food texture; no waxy or glossy CGI look", threshold: "score >= 4/5", severity: MAJOR, fix: regenerate}
    - {id: SLP-V02, method: vision, check: "anatomy: finger count, grips, limbs, eyes, teeth", threshold: "no errors on visible people", severity: BLOCKER, fix: regenerate}
    - {id: SLP-V03, method: vision, check: "lighting physics: single coherent key light, shadows match direction, reflections plausible", threshold: ">= 4/5", severity: MAJOR, fix: regenerate}
    - {id: SLP-V04, method: vision, check: "depth of field plausible: no cutout halos, blur increases with distance", threshold: ">= 4/5", severity: MINOR, fix: regenerate}
    - {id: SLP-V05, method: vision, check: "Indonesian context: setting, props, architecture, weather, cast plausible for the brief's city/segment; no Western default cues", threshold: ">= 4/5", severity: MAJOR, fix: regenerate}
    - {id: SLP-V06, method: vision, check: "cast realism: ordinary, varied Indonesian faces and bodies, not a model-pretty 'AI face'; no resemblance to public figures", threshold: ">= 4/5 and REG-PPL-01 pass", severity: MAJOR, fix: regenerate}
    - {id: SLP-V07, method: vision, check: "within-batch face and pose sameness across the 4 candidates", threshold: "no two candidates judged 'same person/pose'", severity: MINOR, fix: regenerate}
    - {id: SLP-V08, method: vision, check: "stock staging: everyone smiling at camera, thumbs up, spotless set, generic handshake", threshold: "none present", severity: MINOR, fix: regenerate}
    - {id: SLP-V09, method: vision, check: "AI decoration cliches: glowing particles, light rays, lens flare, floating product, splash explosions, over-detailed clutter", threshold: "none unless preset allows", severity: MINOR, fix: regenerate}
    - {id: SLP-V10, method: vision, check: "overall: 'Would a local photographer or the seller plausibly have shot this?'", threshold: ">= 4/5", severity: MAJOR, fix: regenerate}

  banned_phrases:                        # case-insensitive, word-boundary regex; curated, not a validated corpus
    en: ["elevate", "unleash", "unlock", "delve", "tapestry", "seamless", "game-changer", "game changer", "revolutionize", "in today's fast-paced world", "in today's digital age", "look no further", "take it to the next level", "embark on", "a testament to", "whether you're", "dive into", "next-level", "say goodbye to", "discover the magic", "crafted with love", "look and feel your best", "not just a", "the perfect blend"]
    id: ["di era digital", "di era modern", "tak hanya itu", "tidak hanya itu", "mari kita", "menyelami", "tidak dapat dipungkiri", "tak dapat dipungkiri", "krusial", "ke level berikutnya", "rasakan pengalaman", "solusi terbaik", "hadir untuk menjawab", "wujudkan impian", "dengan bangga mempersembahkan", "jangan lewatkan kesempatan emas", "dirancang khusus untuk anda", "perpaduan sempurna", "kualitas premium", "sensasi yang tak terlupakan", "memanjakan lidah", "temukan kesempurnaan"]
    exceptions: "Seller voice samples override: if a phrase appears in the brand's own approved voice samples, allow it."

  output_extension:
    slop_score: "0..100"
    slop_findings: "[{rule_id, severity, evidence: {type: bbox|text|metric, value}, fix: post|regenerate|rewrite, fix_hint, target_agent}]"
```

Notes on the code checks:

- **OCR**: Image Analysis 4.0 Read is synchronous, returns word-level `confidence` and polygons, and lists Indonesian as supported. Use Document Intelligence Read only for document-style inputs; Learn itself points in-the-wild images to Image Analysis Read. Run it on the **base image** so our own Composer text does not interfere.
- **Skin proxy** is the weakest code check (lighting and focus also change Laplacian variance). Treat it as a trigger for the vision check SLP-V01, not as a verdict. **UNVERIFIED** until calibrated.
- **Colorfulness** thresholds use the paper's perceptual bands (about 59 "quite", 82 "highly", 109 "extremely" colourful, from Hasler and Suesstrunk; **verify** against the paper) and, better, a relative threshold vs the brand's own approved images.
- Code checks run in the Guardian service, not inside Foundry's code evaluator sandbox (no network, 2 min limit, doc 16). The Foundry eval can re-score from stored metric values.

## 4. Evaluation

| Test | Setup | Metric | Target (hackathon) |
|---|---|---|---|
| Blind A/B/C preference | Same 10 briefs, 3 arms: **JagaRupa** (full pipeline), **raw gpt-image-2** (one naive prompt, text rendered by the model, no post), **Canva baseline** (Magic Media or a free template filled by a teammate in 10 min). Randomized pairs, arm labels hidden, same crop and caption length. 10 to 20 raters, mix of UMKM sellers and Indonesian Instagram users. Google Form or an in-app `/eval` page. | Pairwise win rate with Wilson 95% CI; Bradley-Terry ranking | JagaRupa wins > 60% vs raw; parity or better vs Canva |
| "Looks AI?" detectability | Same stimuli, question "Foto ini buatan AI atau foto asli?" | % judged AI | JagaRupa at least 20 points lower than raw |
| "Would you post this?" | In product: first-shown pick accepted without regenerate or manual edit | Accept rate per brief; also "Mau posting ini di IG tokomu?" (ya/mungkin/tidak) in the A/B | > 60% ya+mungkin |
| Local authenticity | Question "Terasa Indonesia?" 1 to 5 | Mean | >= 4.0 |
| Copy naturalness | ID native raters score captions 1 to 5 "terdengar seperti penjual asli" vs raw GPT caption | Mean and win rate | > 60% win |
| Slop score trend | Guardian logs `slop_score`, findings by `rule_id`, loop number, `fix` route to App Insights (doc 16) | Dashboard: mean slop score per loop (0 to 3), first-pass pass rate, top 5 rule ids, post-fix vs regenerate share, trend by day and by preset | Upward trend; loop-0 pass rate rising as presets improve |
| Judge calibration | Hand-label 30 images (pass/fail per SLP-V check) | Agreement (Cohen's kappa) Guardian vs humans | kappa >= 0.6 on hard gates |

Caveats: 10 to 20 raters is a directional signal, not a statistically strong result; report CIs honestly. Canva output depends on who makes it; fix the time budget and publish the baseline images.

## 5. UI guidance for the Next.js app (avoid generic AI UI)

| Do | Avoid |
|---|---|
| A local, crafted identity: warm paper off-white, ink-dark text, one or two earthy accents drawn from Indonesian materials (indigo, kunyit, terakota, daun pisang). Keep JagaRupa's own palette distinct from any client brand like BNP. | Purple or blue-violet gradients, gradient blobs, glassmorphism, neon glows |
| Typography with character: an Indonesian-made open-source family such as Plus Jakarta Sans (Tokotype) for UI, paired with a distinctive display face for headings. Note BNP also uses Plus Jakarta Sans; if that confuses demos, pick a different UI family. | Inter/Roboto/system font for everything (Anthropic's named default) |
| Real photography everywhere: onboarding and empty states show the seller's own library photos, or real photos of a demo warung shot on a phone. | AI illustrations, 3D blobs, stock people in the app chrome |
| Metaphors from the craft: a **contact sheet** for the 1-of-4 picker, Guardian feedback as **red-pen annotations** (bbox circles with short notes) on the image, a "shot list" card showing the shot spec in plain Bahasa. | Chat-bubble-only UX; identical 3-column card grids |
| Honest progress: stream partial images (doc 10) and narrate real steps ("Art Director pakai foto produk kamu", "Guardian cek warna", "Composer pasang teks"). | Shimmer skeletons with sparkle icons and "AI is thinking..." |
| Restrained motion: 150 to 250 ms ease-out, only on state changes; `prefers-reduced-motion` respected. | Bouncy springs, confetti, parallax, animated gradients |
| Asymmetric, editorial layouts with generous whitespace; mobile-first for mid-range Android over mobile data (small images, fast first paint). | Desktop-only dashboards dense with widgets |
| UI copy in natural Bahasa santai for UMKM mode, formal Anda for bank mode; specific labels ("Ganti sudut foto", "Warnanya kurang mirip produk"). | "Unleash your creativity with AI ✨", magic-wand buttons everywhere |
| WCAG AA contrast, visible focus states, large touch targets. | Low-contrast grey-on-white "minimal" text |

Practical tip: if a coding agent builds the UI, put these rules in the repo's agent instructions (Anthropic reports results "improve immediately" when told to avoid Inter and purple gradients), and review screenshots against this table.

## Decisions and open questions

Decisions (proposed):

1. Default generation path is **edit with library references + product pixel re-paste**, not text-to-image. Text-to-image only for backgrounds or when the user has no photos.
2. Art Director emits a **validated shot spec**; free-text prompts are never sent directly to the model.
3. Every brand gets **4 to 6 photo style presets** with a LUT; UMKM default is `pagi_di_warung`, with `hp_jujur` offered as "paling natural".
4. **Slop Detector runs as a separate score and gate** alongside the brand rubric; three hard gates (base-image text, product fidelity, anatomy).
5. **Fix-in-post first**: grade, grain, saturation and vignette findings never consume a refine loop.
6. Copywriter writes **Bahasa Indonesia natively** per register preset; EN is a translation of ID, never the reverse.
7. The UI ships with the section 5 rules; no purple gradients, no sparkle icons.

Open questions:

- Does `gpt-image-2` on Azure accept `input_fidelity`, and does it change anything? (Conflicting cookbook statements.)
- How well does a masked edit keep product pixels on `gpt-image-2`? Measure with SLP-C09 before and after re-paste.
- Is Image Analysis 4.0 Read available in Sweden Central, or do we call it cross-region? Alternative: have the vision GPT transcribe text, at lower determinism.
- Which image embedding for SLP-C08/C09: Cohere Embed v4 (doc 14 recommendation) or Azure Vision vectorizeImage (retiring 2028)?
- Can we get 30 consented real UMKM photos quickly to calibrate thresholds?
- Should `hp_jujur` intentionally look "less polished"? Needs the A/B to decide whether sellers prefer authentic or glossy.
- Grain vs Instagram/WhatsApp recompression: what sigma survives without looking dirty?

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Uncalibrated thresholds produce false slop flags and waste loops | Latency, cost, user frustration | Calibrate on day 1; start code checks as MINOR warnings except hard gates; route to post-fix |
| Vision judge grading its own family's output (self-preference) | Inflated scores | Different judge prompt and, if possible, a different deployment for the offline eval (doc 16); human kappa check |
| Product re-paste looks pasted (wrong light, perspective) | Creates a new slop tell | Shot spec controls angle to match library photo angle; color transfer, contact shadow, SLP-C12 and SLP-V03 |
| Over-processing (heavy grain, LUT, vignette) becomes its own "Instagram filter" slop | Dated look | Subtle defaults, per-preset caps, A/B the post pipeline on vs off |
| Indonesian context pack turns into stereotype (batik and rice fields everywhere) | Cultural cliché, offense | Context sampled per brief segment and city; everyday modern Indonesia too (co-working, kos, minimarket without brands); human review of pack |
| Banned-phrase list over-blocks the seller's genuine voice | Stiff copy, user annoyance | Voice-sample exception rule; list is editable per brand |
| Face-similarity or likeness checks miss a real-person resemblance | Legal and brand risk | Fictional-person prompting, REG-PPL-01, no real-person inputs without consent (REG-PDP-01) |
| Image quota (5 img/min) vs `n=4` pickers plus loops | Slow demo | Request quota increase; `quality="low"` for picker drafts, `medium/high` for the chosen one (cookbook says low is strong for latency-sensitive use) |
| Post-processing strips C2PA (doc 10) | Provenance gap | Keep raw output with manifest and link it; IPTC `trainedAlgorithmicMedia` on composed asset |
| Small A/B sample | Weak claim | Report CIs and publish stimuli; frame as directional |

## Sources

Accessed 2026-09-29.

Microsoft Learn and Microsoft docs:
- Azure OpenAI image generation (edit API, input fidelity, mask, 16 input images): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- OCR for images, Image Analysis 4.0 Read: https://learn.microsoft.com/azure/ai-services/computer-vision/concept-ocr
- Azure Vision language support (Indonesian OCR): https://learn.microsoft.com/azure/ai-services/computer-vision/language-support
- Document Intelligence Read model: https://learn.microsoft.com/azure/ai-services/document-intelligence/prebuilt/read
- OCR characteristics and limitations: https://learn.microsoft.com/azure/foundry/responsible-ai/computer-vision/ocr-characteristics-and-limitations
- Multimodal embeddings (image retrieval): https://learn.microsoft.com/azure/ai-services/computer-vision/concept-image-retrieval
- Multimodal search in Azure AI Search: https://learn.microsoft.com/azure/search/multimodal-search-overview
- Internal: [10-foundry-image-models.md](10-foundry-image-models.md), [14-multimodal-rag.md](14-multimodal-rag.md), [16-eval-and-observability.md](16-eval-and-observability.md), [../assets/brand-book-spec.md](../assets/brand-book-spec.md)

OpenAI:
- GPT Image generation models prompting guide (gpt-image-2 params, prompt order, natural photorealism, multi-image, ads): https://developers.openai.com/cookbook/examples/multimodal/image-gen-models-prompting-guide
- gpt-image-1.5 prompting notebook: https://github.com/openai/openai-cookbook/blob/main/examples/multimodal/image-gen-1.5-prompting_guide.ipynb
- Secondary summaries (anti-stock wording, 4-reference claim, **not primary**): https://www.cuty.ai/article/models/gpt-image-2-prompting-guide , https://lumalabs.ai/learning-center/articles/gpt-image-2-complete-guide

Slop definition, audience reaction:
- Merriam-Webster 2025 Word of the Year "slop": https://www.merriam-webster.com/wordplay/word-of-the-year ; AP: https://www.ap.org/news-highlights/spotlights/2025/merriam-websters-2025-word-of-the-year-is-slop/
- NIQ research on AI-generated ads (2024): https://nielseniq.com/global/en/news-center/2024/niq-research-uncovers-hidden-consumer-attitudes-toward-ai-generated-ads/ ; https://www.businesswire.com/news/home/20241212354811/en/NIQ-Research-Uncovers-Hidden-Consumer-Attitudes-Toward-AI-Generated-Ads
- Coca-Cola AI holiday ad backlash: https://www.forbes.com/sites/danidiplacido/2024/11/16/coca-colas-ai-generated-ad-controversy-explained/ ; https://www.today.com/food/trends/coca-cola-ai-generated-holiday-ad-backlash-rcna180647
- AI slop overview: https://en.wikipedia.org/wiki/AI_slop ; Ohio University faculty (Gilmore quote): https://www.ohio.edu/news/2026/05/what-ai-slop-ohio-ai-faculty-experts-explain ; https://lab.imedd.org/en/what-is-ai-slop/

Image tells:
- Plastic skin: https://lifehackedai.com/articles/ai-plastic-skin-fix/
- Artifacts and fixes: https://artsflick.com/blog/fix-ai-image-artifacts/ ; https://imagera.ai/blog/fix-ai-images-that-look-fake-2026
- Spotting guides: https://opticflux.com/how-to-spot-an-ai-generated-image-in-2026-the-tells-that-still-work/79504/ ; https://wedetect.ai/how-to-tell-if-an-image-is-ai-generated ; https://helpedbyanerd.com/en/ai-photos-vs-real-how-to-tell/
- Teal-orange grading: https://hailuoai.video/pages/knowledge/ai-video-color-grading-teal-orange
- AI faces, racial homogenization: https://arxiv.org/abs/2402.01002
- Colorfulness metric: Hasler and Suesstrunk (2003), "Measuring colorfulness in natural images": https://scispace.com/papers/measuring-colorfulness-in-natural-images-2mpesoy4lg

Copy tells:
- Juzek and Ward, "Why Does ChatGPT 'Delve' So Much?" (COLING 2025): https://aclanthology.org/2025.coling-main.426.pdf
- Kobak et al., excess vocabulary: https://arxiv.org/html/2406.07016v1
- Wikipedia, Signs of AI writing: https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing
- Em dash discourse: https://knowyourmeme.com/memes/chatgpt-em-dash ; https://www.plagiarismtoday.com/2025/06/26/em-dashes-hyphens-and-spotting-ai-writing/
- Indonesian AI-writing tells: https://www.tempo.co/digital/4-ciri-tulisan-yang-dihasilkan-oleh-chatgpt-2025609 ; https://www.idntimes.com/tech/trend/ciri-konten-tulisan-yang-dihasilkan-ai-c1c2-01-w8826-wpg9lz ; https://howmanywords.app/id/blog/ciri-ciri-gaya-tulisan-chatgpt
- UMKM copywriting register: https://www.superkilat.com/blog/copywriting-sosial-media-umkm ; https://gubuku.id/bisnis/teknik-copywriting-yang-ampuh-untuk-umkm/ ; https://masoemuniversity.ac.id/artikel/dari-kata-jadi-cuan-peran-bahasa-indonesia-dalam-copywriting-media-sosial/

UI:
- Anthropic, Improving frontend design through Skills (2025-11-12): https://claude.com/blog/improving-frontend-design-through-skills
- Anthropic cookbook, Prompting for frontend aesthetics: https://platform.claude.com/cookbook/coding-prompting-for-frontend-aesthetics
- Community commentary (**secondary**): https://prg.sh/ramblings/Why-Your-AI-Keeps-Building-the-Same-Purple-Gradient-Website ; https://www.theadpharm.com/insights/claude-design-without-the-ai-slop-look

# Research: Auto Brand Kit

All Technical Context unknowns are resolved below. Each entry: Decision, Rationale, Alternatives considered. Sources: doc 19 sections 1 and 6, doc 20 sections 2 and 3, brand book section 12, doc 07 section 5, doc 22, 00-conventions, specs 001 to 003.

## R1. Run kind and workflow shape

- **Decision**: New 001 run kind `brand_kit` (price 0 in the 001 pricing config `config/platform.yaml`, `runKindPrices.brand_kit: 0`), registered in the run kind registry, started through the generic `POST /api/v1/runs` (`kind: brand_kit`) and internally by the auto-start hook (R17). The run builds a new Microsoft Agent Framework graph workflow per run: `prepare` (load eligible assets, working copies, cutouts) then fan-out `logo_clean` (code), `palette` (code), `photo_analyst` (Luna) then fan-in `kit_synthesizer` (Luna) then `kit_validator` (code) then `render` (preset previews, wordmark, logo variants upload, draft write). Each executor emits `run.progress` (steps `brandkit.prepare`, `brandkit.logo`, `brandkit.palette`, `brandkit.photos`, `brandkit.synthesize`, `brandkit.validate`, `brandkit.render`) and `brandkit.section_ready` when a kit card section is final. Terminal `run.succeeded` result `{brandId, draftId}`.
- **Rationale**: Reuses the frozen lifecycle (202, SSE replay, 200 s close, fair queue, 0-credit reserve/settle); fan-out/fan-in cuts wall time; only two model calls as doc 19 1.2 prescribes.
- **Alternatives**: Dedicated `POST /brand/kit-runs` endpoint (duplicates admission logic; rejected). A single multimodal call doing everything (loses code-first guarantees; rejected).

## R2. Input selection and pre-fill

- **Decision**: `BrandService.suggest_inputs(ctx)` reads the 003 repository: logo candidates = `category == logo` or `slot == logo`, composition-eligible, best `quality.score`; products = composition-eligible `product`/`packaging`, one cover per `skuClusterId` by quality, then fill by quality up to 10. Answers pre-filled without a model call: category from a configured mapping of library `description.tags` and verbalization category terms (for example `keripik`, `sambal` to `makanan_olahan`), channels default `[shopee, instagram, whatsapp]`, halal status `unknown` (shown as "Belum dijawab"), target buyer and tone empty with placeholder examples. The photo analysis call later confirms or corrects the category (a correction is shown as a warning, never silently applied to seller answers).
- **Rationale**: FR-003 "without an extra model call"; the library already holds verbalizations.
- **Alternatives**: An LLM pre-fill call (third call, slower onboarding; rejected).

## R3. Logo cleanup and quality

- **Decision**: Reuse the 003 segmenter (rembg BiRefNet CPU, loaded once) on the logo working copy; alpha threshold 128, largest connected component check (`dominantComponentMin 0.85`), trim to alpha bbox, pad 8% to square, variants via Pillow: `primary.png` (transparent), `on_dark.png` (mark on the dark neutral), `mono_white.png`, `mono_black.png` (alpha as mask, flat fill). Quality: short edge >= 400 px after trim, foreground 5% to 90%, skew estimate from minimum-area rectangle angle <= 12 degrees, and `photo_analyst.logo.isScreenshot` false. Failures set `logo.quality.status = needs_retake` with tip id from a small catalog (`brandkit.tip.logo_front_light`, `brandkit.tip.logo_closer`, `brandkit.tip.logo_no_screenshot`). A logo whose own alpha is transparent on at least 2% of its pixels (`sourceAlphaMinTransparent`) keeps that alpha and skips segmentation, so open marks (ring badges, outlined text) stay open; the model and the palette fallback see it flattened on white. Wordmark (no logo): rendered in code with Pillow and the chosen headline font, stored as `wordmark.png` plus the text and font.
- **Rationale**: Doc 19 1.4; constitution VI (never to an image model).
- **Alternatives**: Vectorize the logo (out of scope, alters the mark).

## R4. Palette, color math and contrast

- **Decision**: New module `app/brand/color.py` (numpy only): sRGB to linear to XYZ (D65) to CIELAB, CIEDE2000 (Sharma 2005 reference implementation, verified against the 34 published test pairs), WCAG 2.x relative luminance and contrast. Sampling: logo foreground pixels weight 0.6, product cutout foreground pixels weight 0.4 (1.0 without logo) resized to 256 px; exclusion of L* > 95 and L* < 8 unless their share of logo foreground is >= 25%. Clustering: Pillow `quantize(colors=8, kmeans=4)` on the weighted sample, then greedy merge in Lab where CIEDE2000 < 10 (area-weighted mean). Ranking by `area * (0.5 + chroma/100)`. Roles per doc 19 1.3; neutrals derived from primary hue: dark (L* 18, C* 6) and light (L* 96, C* 4). Degenerate palettes (fewer than 3 distinct clusters) derive a tint and a complementary accent (hue +180 degrees, chroma capped at 60), marked `provenance: derived`. Contrast pairs computed for every ordered text/background pair; >= 4.5 kept as approved, the neutral dark on neutral light pair always passes by construction. 003's `dominantColors` are not reused for clustering (they are whole-image, not foreground-weighted) but serve as a fallback when a cutout is missing.
- **Rationale**: FR-013, FR-014; same math later used by Guardian palette checks (shared module).
- **Alternatives**: `colorthief` (no Lab merge), `colour-science` (heavy dependency; rejected for image size).

## R5. Model calls and structured outputs

- **Decision**: Two calls through the 001 model client with `CHAT_REASONING_EFFORT=xhigh` on `chat`, fallback `chat-fallback` at `high` on 429, 5xx or timeout (60 s first attempt). (1) `photo_analyst`: logo plus up to 10 working copies at <= 1536 px long edge (low detail for products, high for the logo), strict JSON schema [contracts/photo-analysis.v1.schema.json](contracts/photo-analysis.v1.schema.json). (2) `kit_synthesizer`: swatch image (code-rendered strip of candidates with index labels), logo, 2 best product photos, the photo analysis JSON, answers, the catalogs (font whitelist, preset catalog with ids, register presets, context pack) and category rules summary; strict schema [contracts/kit-synthesis.v1.schema.json](contracts/kit-synthesis.v1.schema.json). The model refers to colors only by candidate index and to fonts and presets only by enum id, so it cannot invent values; bilingual fields carry `id` (source) and `en` (rendering) produced in the same call. Stable prefix (system prompt, catalogs) first for prompt caching. Malformed output: one repair retry on the same deployment, then fallback deployment, then run fails with `BRANDKIT_SYNTHESIS_FAILED`.
- **Rationale**: Doc 19 1.2 (two calls), doc 22 (Brand Kit on Luna xhigh), constitution IX; enum-only references enforce FR-016 by construction.
- **Alternatives**: Separate color-naming call (third call; rejected); letting the model output hex (validator burden; rejected).

## R6. Validator and rule id registry

- **Decision**: `app/brand/validator.py` runs in code after synthesis and after every draft edit: pydantic model validation, color provenance (every palette color is a candidate, a derived color or `source: seller`), recomputed contrast, font and preset enums, 4 to 6 presets with exactly one default and `hp_jujur` present (added if missing), banned phrase scan (case-insensitive word-boundary regex over generated text; generated hits are rewritten by dropping the sentence and adding a warning; seller hits are flagged per FR-035), weights sum 100, hard gate ids present in `config/brand/rule_ids.yaml` (seeded from brand book section 12, doc 07 section 5, doc 20 SLP ids; replaced by 008's registry). Warnings carry codes (`palette.derived`, `logo.needs_retake`, `category.mismatch`, `text.banned_removed`, `product.missing`).
- **Rationale**: FR-024; deterministic, cheap, explainable.
- **Alternatives**: LLM self-check (non-deterministic; rejected).

## R7. Rubric template and category mapping

- **Decision**: `config/brand/rubric_templates/umkm-default.v1.yaml` holds the section 12 shaped template with placeholders for palette, fonts, banned terms and brand name; `app/brand/rubric.py` instantiates it (pure function of template + profile + category mapping). `config/brand/category_packs.yaml` maps category to extra hard gates (`makanan_olahan`, `minuman`, `katering`: `BPOM-FOOD-01`; `kosmetik`: `BPOM-COS-01`), banned term groups and rules pack refs; channel ids map to channel pack refs (`channel/marketplace-id@1`, `channel/meta@1`, `channel/whatsapp@1`, `channel/food-delivery-id@1`); global refs `global/uupk-id@1`, `global/epi-id@1`, `global/pdp-id@1`, `global/ai-disclosure@1`, `global/slop-detector@1` (no tier pack). Hard gate ids: `PROD-01`, `PROD-02`, `HAL-01`, `REG-AI-03`, `REG-SAFE-01`, `CH-MAIN-01` (doc 19's `CLM-HALAL-01` is renamed to the doc 07 id `HAL-01`, `CLM-HEALTH-01` is replaced by the category gate). Rubric id `umkm-<brandId lowercased>` (rubric ids are lowercase), version `<kitVersion>.0.0`, `effective_date` = confirmation date. The rubric has no tier field; pass 75 and loop cap 2 are fixed by the schema (the enterprise fixture was removed by the 2026-09-30 descope).
- **Rationale**: FR-025 to FR-030, constitution III (rules as data; no tier).
- **Alternatives**: Hard-coded rubric in Python (violates III).

## R8. Style presets and LUT recipes

- **Decision**: `config/brand/style_presets.yaml` catalog (doc 20 2.2 UMKM presets: `pagi_di_warung`, `flatlay_pasar`, `teras_golden_hour`, `hp_jujur`, `kertas_polos`; plus `etalase_toko` and `kain_batik_alas` so fashion and craft sellers can reach 4 to 6 fitting presets) with look, lens, light, surfaces, negative cues, `categories[]` fit and a default LUT recipe. LUT recipe = parameters `{base: warm_natural|neutral_muted|warm_lifted|minimal|brand_paper, temperatureK: -800..800, tint: -20..20, saturation: 0.7..1.1, contrast: 0.85..1.15, blackLift: 0..0.08, grainSigma: 0..4, vignettePct: 0..15, sharpenPercent: 0..80}`; the kit may tune within bounds (synthesis returns bounded deltas, code clamps). `app/brand/lut.py` builds a 17-point 3D LUT from a recipe and applies it with numpy trilinear interpolation plus grain, vignette and unsharp mask; the same module is the Composer's grading step in 006. Previews: 512 px, one product working copy, per selected preset, stored as JPEG in the draft blob folder.
- **Rationale**: FR-020, FR-021; doc 20 techniques 6, 12 to 15; recipe is data, deterministic.
- **Alternatives**: Ship `.cube` files per brand (opaque, not tunable; rejected).

## R9. Storage layout

- **Decision**: Cosmos `jr/brands` (HPK `/tenantId`, `/id`, created by 002). Documents: `brand` (`id = brandId = "b-<ulid>"`), `brand_kit_version` (`id = "bkv-<brandId>-<n>"`), `brand_kit_draft` (`id = "bkd-<ulid>"`), `brand_regulated` (`id = "reg-<brandId>"`). Blob container `brandkits` (prefix `<tenantId>/brandkits/<brandId>/`, subfolders `drafts/<draftId>/` and `v<n>/`). Certificate photos in `brandkits` under `<tenantId>/brandkits/<brandId>/regulated/`. There is no `brandbooks` container or per-tenant knowledge source (removed by the 2026-09-30 descope; the only Foundry IQ KB is the shared `kb-umkm-playbook` in 008).
- **Rationale**: Doc 19 1.7 (Cosmos source of truth, Markdown in Blob, no per-UMKM KB), 00-conventions, 002 containers.
- **Alternatives**: Indexing `brandbook.md` into a per-tenant knowledge base (rejected: no per-tenant KBs; Cosmos is the source of truth).

## R10. Versioning, confirm and concurrency

- **Decision**: Versions are immutable documents. Confirm: (1) read brand with ETag, compute `n = latestVersion + 1`; (2) create `bkv-<brandId>-<n>` (create-only; a 409 means another confirm won: return `BRANDKIT_CONFLICT`); (3) render brand book and copy draft files to `v<n>/`; (4) patch brand `activeVersion = n`, `latestVersion = n`, `draftId = null` with `If-Match`; (5) delete draft; (6) audit. HPK makes each document its own logical partition, so no cross-document transaction; a reconciler (every 5 minutes) completes a confirm whose version exists but brand pointer lags, and removes orphan draft folders after 7 days. Draft edits use `If-Match` on the draft (412 to `BRANDKIT_CONFLICT`). Rollback is the same confirm path with content copied from version K and `rollbackOf = K`.
- **Rationale**: FR-036, FR-037, FR-040; idempotent under races.
- **Alternatives**: Single brand document embedding all versions (2 MB item limit, contention; rejected).

## R11. Resolve service and caching

- **Decision**: `BrandService.resolve(ctx, *, version: int | None = None) -> ResolvedBrand | None` returns the frozen [resolved-brand.v1](contracts/resolved-brand.v1.schema.json) object. Point read of `brand` (active pointer, regulated revision) every call; version documents cached in-process (LRU 256, key `(tenantId, brandId, version)`, immutable so no invalidation); regulated profile read each call (small). Product references are filtered through the library repository (drop deleted or ineligible, add warnings). Exposed read-only as `GET /api/v1/brand/resolved` for a debug view and tests, and as a Python service for 006, 007, 008 and 011.
- **Rationale**: FR-042 to FR-045, SC-009 (p95 < 300 ms).
- **Alternatives**: Resolve by value copied onto every run in advance (006 will snapshot the pinned version itself).

## R12. API surface and BFF

- **Decision**: All brand operations are Server Actions in `lib/actions/brand/` calling `internalFetch`; no new Route Handler (kit progress uses the existing `app/api/v1/runs/[id]/events` SSE; downloads and previews use per-blob read links, same justified interpretation as 003). Api routes in `services/api/app/api/v1/brand.py` per [contracts/openapi.brand.yaml](contracts/openapi.brand.yaml). `CreateRunRequest.kind` enum gains `brand_kit` with input schema `BrandKitRunInput`.
- **Rationale**: Constitution I; data access convention.
- **Alternatives**: Streaming the brand book through a Route Handler (unneeded egress).

## R13. Event addition

- **Decision**: Add `brandkit.section_ready` to run event schema v1 (additive: enum entry, one `if/then` block, one example): `data = {section: logo|palette|typography|tone|photography|presets|do_dont|rubric, status: ready|warning, warningCodes[]?, draftId}`. No colors, text or links in events; the kit card refetches the draft section via a Server Action (debounced 500 ms).
- **Rationale**: Live kit card (US1) without leaking content in events; tenant ids never in events.
- **Alternatives**: Put section content in events (larger, bypasses validator view; rejected).

## R14. Regulated profile formats and reminders

- **Decision**: `config/brand/regulated.yaml` holds patterns: PIRT `^P-?IRT\s?(No\.?)?\s?\d{15}$` normalized to 15 digits; BPOM `^(MD|ML)\s?\d{12}$`, `^NA\s?\d{11}$`; halal certificate `^ID\d{2}\d{3}\d{8,12}$` (SIHALAL style, UNVERIFIED) plus a legacy MUI pattern accepted with a warning; issuer enum `BPJPH`, `MUI_legacy`; reminder window 30 days. Status computed at read time (`valid`, `expiring`, `expired`, `none`); no scheduler. Certificate photo optional, same upload route pattern as 003 is NOT added: the photo is picked from the library (`category other`, excluded from composition) to avoid a second upload path.
- **Rationale**: FR-048 to FR-052; formats unverified, so data not code.
- **Alternatives**: Registry lookup (unavailable; out of scope).

## R15. Permissions, demo policy, audit

- **Decision**: Permissions `brand.read` and `brand.write` (`owner`, the only tenant role) added to the 001 permission map. Demo allowlist additions: `POST /api/v1/runs` already allowed for demo kinds (add `brand_kit` to the demo run kinds), `PATCH /api/v1/brand/kit/draft`, `POST /api/v1/brand/kit/draft/confirm`, `DELETE /api/v1/brand/kit/draft`, `POST /api/v1/brand/kit/versions/*/rollback`; `PUT /api/v1/brand/regulated` stays refused (`DEMO_READ_ONLY`). The api mirrors the rule. Audit actions: `brand.kit_confirmed`, `brand.kit_rolled_back`, `brand.draft_discarded`, `brand.regulated_updated`, `brand.autostart_triggered`.
- **Rationale**: FR-055; 001 central demo guard.
- **Alternatives**: Demo fully read-only (breaks storyline).

## R16. Fonts

- **Decision**: The 10 OFL families (static TTF subsets Latin + Latin Extended) are vendored under `services/api/assets/fonts/` with their `OFL.txt` and a `fonts.yaml` catalog (family, weights, classification, category fit), and under `public/fonts/` as WOFF2 loaded with `next/font/local` only on the kit card (lazy, per chosen pairing) to keep the PWA budget. Checksums pinned.
- **Rationale**: FR-017; Composer can always render (006); OFL permits bundling.
- **Alternatives**: Google Fonts CDN (third-party call from the browser, privacy; rejected).

## R17. Auto-start after first ingest

- **Decision**: `brand.autoStart` state on the brand doc (`pending` on tenant creation for UMKM, `done` or `skipped` after). The `library_ingest` run kind calls a post-terminal hook `BrandService.on_library_ingest_succeeded(ctx, run)`; if `pending`, eligible products >= 3 and no active kit run, it admits a `brand_kit` run as the ingest's requesting user (same admission path, 0 credits) and sets `done`. The library progress screen follows the new run id through a `run.succeeded` result field `followUpRunId` (additive, optional).
- **Rationale**: FR-007; demo storyline.
- **Alternatives**: Client-side trigger (fragile if the phone closes).

## R18. Brand book rendering

- **Decision**: Jinja2 Markdown templates `services/api/app/brand/templates/brandbook.{id,en}.md.j2` rendering sections in brand book order (1 story and tagline, 2 logo, 3 palette and approved pairs, 4 typography, 5 photography and presets, 6 tone, 11 do and don't, 12 rubric YAML); regulated data excluded. Rendered on confirm to `v<n>/brandbook.id.md` and `brandbook.en.md`; download link valid 15 minutes.
- **Rationale**: FR-046, FR-047.
- **Alternatives**: PDF now (out of scope).

## R19. Demo seed

- **Decision**: `services/api/seed/brand/t-umkm-busari.json` (fictional kit input answers and expected palette) and `scripts/seed_demo_brand.py` running a real `brand_kit` run over the seeded library, then confirming as version 1 and writing fictional regulated data (halal certificate covering one SKU, PIRT on another). Idempotent (skips when `activeVersion >= 1`). Post-provision step `infra/hooks/postprovision.d/61_seed_brand.py` after `60_seed_library.py`.
- **Rationale**: Demo reliability with real Azure (no mock mode).
- **Alternatives**: Hand-written kit JSON (would not exercise the pipeline; kept only as the contract example).

## R20. Testing scope

- **Decision**: PR (no Azure): contract tests for the OpenAPI fragment snapshot, event schema addition and example, `brand-kit-version.v1`, `rubric.v1`, `resolved-brand.v1`, `photo-analysis.v1`, `kit-synthesis.v1` examples plus pydantic round-trip, flat-schema lint (no `anyOf`, `oneOf`, `allOf`), i18n parity for `brand.*` and `errors.BRANDKIT_*`, CIEDE2000 and WCAG golden values, rubric instantiation golden test (UMKM example validates; pass 75, loop cap 2, no tier field), cross-tenant api suite with fixtures (001 precedent). Live on main/manual: `@pytest.mark.live` cross-tenant suite on `dev`, Playwright happy path extended with "open kit card of seeded tenant, swap one color, confirm" (no image engine call, no new kit run to save time).
- **Rationale**: Constitution XIII.
- **Alternatives**: Unit tests for every stage (not required).

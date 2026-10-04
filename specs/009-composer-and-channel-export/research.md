# Research: Composer and Channel Export (009)

All decisions below resolve the Technical Context of [plan.md](plan.md). No NEEDS CLARIFICATION remains. Sources: doc 09, doc 19 sections 2.2 to 4, doc 20 techniques 9 to 16 and 28, brand book sections 2 to 4, 7, 8, 10, doc 10 C2PA, 001 to 008 plans and contracts, constitution v1.0.0.

## R1. Catalog: extend the 006 file, not a second store

- **Decision**: Keep `services/api/config/channel_packs.yaml` (seeded by 006 T005) as the single catalog and extend it additively: top-level `catalogVersion`, `checked`, `defaults`, `groups` (pack group id, version, channel ids), `packs` (006 seed fields unchanged plus doc 09 fields), `checks` (CH-001 to CH-027 metadata) and `openItems` (doc 09 open questions 1 to 12). The frozen schema `channel-pack-catalog.v1` validates it in CI. The api loads it once at startup into an immutable `ChannelCatalog`; each run snapshots `catalogVersion` and group versions on the run document when the Composer first runs (the 006 run doc gains `composer.catalogVersion`).
- **Rationale**: Protocol requirement and 006 R16 ("009 extends the same file and schema additively"); constitution III and VIII (versioned YAML, no code change); simplest runtime.
- **Alternatives**: Publishing channel packs into the 008 `rules_packs` container (second source of truth, new publish kind, pack schema does not fit sizes and safe zones); one pack file per platform (breaks the 006 loader).

## R2. Channel ids and pack groups

- **Decision**: 006 ids are canonical (`^[a-z][a-z0-9_]{2,40}$`). New ids follow doc 09 placements with underscores (see [contracts/channel-pack-catalog.md](contracts/channel-pack-catalog.md)); each pack records `specRef` (doc 09 id, for example `tts.main`). `tokopedia_main` and `tiktokshop_main` stay separate selectable ids sharing values. Groups: `channel/marketplace-id` (Shopee, Tokopedia, TikTok Shop, Lazada, Blibli), `channel/meta` (Instagram, Facebook, Meta catalog), `channel/whatsapp`, `channel/food-delivery-id`, `channel/tiktok`, `channel/google-merchant`, each `version: 1` (the former `channel/enterprise-social` group was removed by the 2026-09-30 descope). The 004 refs (`channel/marketplace-id@1`, `channel/meta@1`, `channel/whatsapp@1`, `channel/food-delivery-id@1`) therefore resolve.
- **Rationale**: 004 catalogs and 008 FR-015 pass `channel/*` refs to a provider; 006 brief pattern forbids dots.
- **Alternatives**: Doc 09 dotted ids (break 006 brief schema); one group `channel/id-umkm` (breaks 004 refs).

## R3. Generation mode and platform AI rule

- **Decision**: Keep 006 `generationMode` (`generate`, `cutout_on_white`, `real_photo_only`) as the execution switch and add doc 09 `aiGenerationAllowed` as the platform rule. CI lint: `none` requires `real_photo_only`; `packshot_only` requires `cutout_on_white` (Mode A, no model call, per synthesis C15, even though the platform would tolerate a generated white packshot); `full*` requires `generate`. `full_with_disclosure` adds CH-021; `full_with_metadata` (Google) makes CH-018 BLOCKER.
- **Rationale**: Constitution IV; doc 09 section 7.
- **Alternatives**: Single field (loses the platform tolerance for audits).

## R4. Crop planning from masters

- **Decision**: `crop_planner.plan(pack, masters, product_box, negative_space)`: choose the master with the same ratio if present; else the master whose largest centred crop at the pack ratio contains the product box plus 4% margin and the negative-space zone, with required scale at most 1.25x; crop window slides from centre toward the product box to keep it whole; then Lanczos resize to exact size. No padding or outpainting. Failure gives missing reason `no_compatible_master`. For `real_photo_only`, the source is the library working copy after EXIF orientation; a crop keeps the saliency box (OpenCV spectral residual saliency plus 003 subject box when present).
- **Rationale**: 006 R4 (single 9:16 master preferred, crop others), doc 09 section 7 (2 to 8 px crops), CH-002 (no upscale above 1.25x).
- **Alternatives**: Outpainting via the image engine (spends quota, generated pixels on food packs); letterboxing (fails CH-001 intent and looks cheap).

## R5. Mode A packshot

- **Decision**: Product cutout (003 `cutouts`, alpha PNG) scaled to the pack fill target (midpoint of `productFillPct`, default 80%) measured on the alpha bbox, capped by 1.25x upscale; centred with 2% downward offset; contact shadow = blurred ellipse under the bbox base, 35% opacity, radius 3% of the short side, drawn on the background layer only; background `#FFFFFF` (`pure_white_ffffff`) or `#F7F7F5` (`white_or_plain_neutral`, only if brand prefers). No grade on product pixels (CH-020 SSIM at least 0.95 inside mask).
- **Rationale**: Doc 19 section 2.2 Mode A; doc 09 CH-007, CH-008, CH-020.
- **Alternatives**: Model packshot (quota, fidelity risk).

## R6. Grade pipeline: parametric LUT, vignette, sharpen, grain

- **Decision**: Compile the 004 `LutRecipe` (base look, temperature, tint, saturation, contrast, black lift) into a 33-point 3D LUT (NumPy trilinear interpolation, cached per recipe hash in process). Order on the photo layer per channel after resize: LUT, vignette (`vignettePct`, feathered radial, skipped when 0 or preset `minimal`), one `UnsharpMask(radius=1, percent=sharpenPercent, threshold=3)`, then luminance-only Gaussian grain (`grainSigma` scaled by width/1080, seeded by `hash(runId, channelId)`, 1.2x in shadows). Masters receive only composite-back fixes; grading happens per channel so grain is never resized.
- **Rationale**: Doc 20 techniques 12 to 15; FR-014; determinism (FR-063).
- **Alternatives**: `.cube` files per preset (004 stores parametric recipes, not files); `pillow-lut` dependency (not needed).

## R7. Typesetting engine

- **Decision**: Pillow `ImageFont.truetype` with the vendored 004 OFL fonts (`services/api/assets/fonts/`) and the BASIC layout engine (Latin only, no libraqm dependency); greedy line breaker on spaces with no hyphenation; font size search from template size down to the role minimum; ALL CAPS only for labels up to 3 words; Indonesian number formatting via a small formatter (`Rp25.000`, `3,5% p.a.`, English `IDR 25,000`, `3.5% p.a.`); emoji stripped from image text (they stay in captions); glyph coverage checked with the font's cmap, fallback to the legal font, else `CMP-TXT-03`.
- **Rationale**: Constitution VI; brand book section 4; minimal dependencies.
- **Alternatives**: HTML/CSS rendering with a headless browser (heavy image, slow cold start); Cairo/Pango (system deps in the container).

## R8. Layout templates as data

- **Decision**: `config/composer_layouts.yaml` (versioned) defines templates per aspect class (`square`, `portrait`, `story`, `landscape`, `banner`) and variant (`standard`, `footer_strip`, `outlet_card`): role slots as fractions of the safe area, alignment, order, template font sizes relative to canvas width, plate rules, footer strip height 10 to 14% when disclaimers need a strip, AI label right-aligned in the strip. Negative space from the shot spec (`zone`) biases the headline slot. The effective safe zone per side is `max(pack.safeZone, brand.layout.marginPx)`; brand margins come from the resolved profile or 5% of the shorter side by default.
- **Rationale**: Brand book sections 7 and 8; FR-019 to FR-021; rules as data.
- **Alternatives**: Hard-coded layouts per channel (32 variants in code).
- **Note (2026-10-04, product clearance)**: Slots are fractions of the safe area and do not know where the product landed, so on a master whose product filled the reserved text zone the headline plate covered the pouch top and the CTA plate cut its base (final gate SLP-C09 BLOCKER). Overlays now keep a clearance (`composer.yaml` `layout.productClearancePctOfShortSide`, 2%) around the product box: a text box with its plate padding, the logo or the halal mark whose slot hits the product moves to the free band above, below or beside it (larger font first, then closest to the slot; marks try the mirrored slot); an optional element with no room is skipped with reason `product_clearance`; a required one stays and is flagged (`CMP-TXT-01` headline, `CMP-TXT-02` legal).
- **Note (2026-10-04, AI label scope)**: AI-01 (`global/ai-disclosure`, `when: flags_any [ai_generated_pixels]`, marketplace mains excluded) is read per file: the final gate input requires the AI label only on files that carry generated pixels (`digitalSourceType` other than `none` or raw generation ids in the lineage) and only on channels named by the disclaimer's 008 `channels` scope. A Mode A packshot or a real photo is the seller's own photo, has no generated pixels and needs no label, consistent with `aiLabel` in `composer.yaml` and CH-021. The final gate also snaps OCR words that spell a required disclaimer under I/l/1 and O/0 folding to the disclaimer text (sans-serif "AI" reads as "Al") and leaves words inside the placed logo and halal mark out of the stray-text check (the logo wordmark is not stray copy).

## R9. Contrast measurement and remediation

- **Decision**: WCAG 2.x relative luminance; per text box compute the text color luminance and the background luminance at the 5th and 95th percentiles of the rendered photo pixels under the box (dilated by 4 px) and take the worst ratio. Thresholds from `config/composer.yaml`: 4.5 for legal, disclaimer and body; 3.0 for headline at least 24 px at 1080 width. Remediation order: approved pair from the brand palette (004 `approvedPairs`, brand book 3.5), flat plate (palette color, 1X padding, corner radius 0 to 4 px, opacity 100%), move to footer strip. Measured ratio stored in the layout record (`contrast`).
- **Rationale**: FR-023; the 007 final gate contrast check reads layout contrast; pure flat design (no scrim gradients).
- **Alternatives**: Mean background luminance (misses busy areas); semi-transparent scrims (look like AI templates, fail contrast on highlights).
- **Note (2026-10-04, busy backgrounds)**: the luminance ratio alone passed a red headline over chillies, rice and a plate (3.17 against the 3.0 large-text floor) that was unreadable, and the final gate OCR turned it into stray words (SLP-C07 BLOCKER, run r-01M42VJMCV7Z7JP5X7EB45ZQKH). Text now also gets a plate when the region under it is busy, with the logo thresholds (`contrast.busy`: luminance std above 42 or Laplacian variance above 350), measured on the region box-downscaled by 4 so preset grain (sigma up to 4) does not count as detail: a plain wall scores 18 to 62 with grain 0 to 6, the busy food region about 2200.

## R10. Logo and halal mark placement

- **Decision**: Logo variant chosen by background luminance of the target corner (light: primary full color; dark: `on_dark`/reversed; mono only when the brand requires). Size = clamp(template percent of canvas width, brand min px, brand max percent); default 18 to 24% of width. Clear space 1X where X = 12% of logo height when the brand does not define it. Busy check: Laplacian variance and luminance std in the logo box above thresholds triggers the plate. Halal mark: official 008 platform asset `assets/platform/marks/halal-bpjph.png`, scaled to at least 64 px short side (UMKM default 9% of width), placed in the corner diagonal to the logo or next to the product, never on overlay-free packs; certificate validity re-checked on the composition date via `BrandService.product_regulated`.
- **Rationale**: Brand book section 2; 008 FR-040 and FR-061; constitution VI.
- **Alternatives**: Vision-guided placement (cost, nondeterministic).

## R11. Co-brand and partner assets (removed)

- **Decision**: Removed by descope (2026-09-30). There are no co-brand bank + merchant layouts, no partner brand assets, no additive `partner` field on the 003 LibraryAsset and no `enterprise.partnerId` brief field.
- **Rationale**: Constitution v2.0.0 Product Scope (UMKM only).

## R12. Encoding and quality search

- **Decision**: sRGB conversion (embedded ICC profiles converted with Pillow ImageCms, then the profile is written as sRGB); JPEG binary search over quality 90 to 60 (at most 6 encodes) with `optimize=True`, `subsampling=2` (4:2:0) and `progressive=True` from the first attempt when the cap is under 1 MB; target `min(maxFileKb, defaults.exportTargetKb)`; PNG only when the pack lists `png` first (none by default). Over-cap after quality 60 gives `CH-003` BLOCKER.
- **Rationale**: Doc 09 export defaults; FR-031.
- **Alternatives**: mozjpeg (native dependency), resizing below pack size (breaks CH-001).

## R13. Metadata: strip and provenance

- **Decision**: Files are written from pixel data only (no EXIF copied), which removes GPS, camera and owner fields by construction. For files with generated pixels, write XMP (Pillow `xmp=` save argument for JPEG APP1 and PNG iTXt) with `Iptc4xmpExt:DigitalSourceType` = `http://cv.iptc.org/newscodes/digitalsourcetype/compositeSynthetic` (or `trainedAlgorithmicMedia` when the file is 100% generated, for example a scene without a product), `dc:description` "AI generated image composed by JagaRupa", and `xmpMM:DerivedFrom` with the lineage id (no URLs, no tenant ids). The raw generation keeps its C2PA manifest in `raw-generations` (005). Read-back uses Pillow `getxmp()` (requires `defusedxml`, added) and `getexif()` to assert absence of GPS and camera tags.
- **Rationale**: Clarification Q3; doc 10 options 1 and 2; Google IPTC requirement (doc 09 section 6).
- **Alternatives**: exiftool binary (system dependency); c2pa-python re-sign (pilot, needs certificate).

## R14. Content Safety on composed assets

- **Decision**: One `analyze_image` call (`azure-ai-contentsafety`, existing 002 endpoint, keyless) per composed asset on the JPEG bytes (all packs are within 4 MB and 2048 px after a downscaled copy for 1440x1808 and larger), one retry; result mapped to `safety {worstSeverity, categories, analyzedAt}`; on failure the field is omitted (007 fails closed).
- **Rationale**: Clarification Q5; 006 out-of-scope note assigns final-asset content safety to 009.
- **Alternatives**: Guardian runs it (duplicates 007 fallback path as the norm).

## R15. Channel check provider and OCR reuse

- **Decision**: `ChannelPackProviderImpl` registered with 008 `RulesHook.channel_checks` and a `resolve_group(ref)` method used by 008 resolution. Signature extended additively: `channel_checks(ctx, composed, brand, ocr=None)`; 007 passes its Read OCR lines for the composed asset (additive argument) so OCR runs once; `validate_channel_spec` calls Vision Read itself when no OCR is supplied. Evaluators live in `app/channels/checks/` (one module per CH family); code thresholds and lexicons come from the catalog `checks` section; vision-decided parts return `delegated` results with a pack instruction that 007 includes in its vision judge prompt (like 008 `visionRules`). QR and barcode detection with OpenCV `QRCodeDetector` and `barcode.BarcodeDetector` (opencv-python-headless 4.10, already added by 007); no pyzbar (system zbar).
- **Rationale**: 008 contracts README (`channel_checks` delegates to a 009 provider); constitution V (code before vision).
- **Alternatives**: Separate OCR in the provider (double Vision cost).

## R16. `validate_channel_spec` service

- **Decision**: `ChannelValidationService.validate(ctx, channelId, imageRef | imageBytes, layout?)` in the api, exposed as `POST /api/v1/channel-packs/validate` (internal ingress, used by 011's MCP server and by operators); request and response schemas frozen here as `validate-channel-spec.v1` (flat, no combinators) and mirrored as the MCP tool schema `contracts/mcp/validate_channel_spec.json` for 011 to register unchanged. Bytes limit 8 MB; bytes are never stored; image references are resolved through tenant blob paths (not found otherwise). Lineage-dependent checks (CH-019, CH-020, CH-021) return `not_evaluated` for raw bytes.
- **Rationale**: Synthesis L6 (`validate_channel_spec` tool); FR-045, FR-046.
- **Alternatives**: MCP-only implementation (011 would duplicate check logic).

## R17. Post-fix catalog

- **Decision**: `config/post_fix_ops.yaml` (versioned) maps rule ids to operations with parameters and stage (`master` or `channel`): `saturation_pullback` (SLP-C01, SLP-C02), `regrade` (SLP-C03), `reduce_sharpen` (SLP-C05), `add_grain` (SLP-C06), `repaste_cutout` (SLP-C09, SLP-G02, PROD-01, MKT-ALL-04), `relayout_footer` (AI-01, CMP-CON-01, CMP-TXT-02), `replace_logo` (BRD-UMKM-01), `reencode` (CH-003), `strip_overlays` (CH-005, CH-006, MKT-SHP-01, MKT-TTS-01), `rewhiten_background` (CH-007, MKT-SHP-03), `rescale_product` (CH-008), `relayout` (CH-014, CH-015, CH-016, MKT-ALL-01), `rewrite_metadata` (CH-018). Unknown ids give INFO `CMP-FIX-01`.
- **Rationale**: 007 routes `post` findings with rule ids only; doc 20 technique 28.
- **Alternatives**: Fix operations in the finding payload (007 contract has no op field; would couple Guardian to Composer internals).

## R18. Listing pack delivery and share

- **Decision**: Server Actions call `GET /api/v1/runs/{runId}/listing-pack` (view), `GET .../listing-pack/assets/{composedAssetId}/link?purpose=preview|download|share` and `GET .../listing-pack/zip?purpose=download|share` (both return a 15-minute per-blob read link; download and share purposes are refused with `EXPORT_LOCKED` unless approval is `approved`; they write an audit entry). ZIP built server-side with `zipfile` (stored, not deflated: JPEGs do not compress), content-hash cached at `runs/<runId>/exports/listing-pack-<hash8>.zip`. The client fetches files via the read links (002 CORS `GET, HEAD` from the web origin), builds `File` objects and calls `navigator.share({files, text})` after `navigator.canShare({files})`; fallback: trigger downloads and open `https://wa.me/?text=<encoded caption>`. All link operations are GET so demo sessions keep working without changing the allowlist; the approval recorded on the first download, ZIP or share is a separate POST to the 010 decision operation, already on the demo allowlist (010 FR-053).
- **Rationale**: Synthesis C5 (Web Share API with files plus `wa.me`); 001 R6 read links; 003 precedent (browser reads Blob via per-blob links); constitution I.
- **Alternatives**: Streaming files through a BFF Route Handler (extra hop, memory on the web container); POST export endpoint (blocked for demo sessions).

## R19. Approval gating

- **Decision**: `ExportGate.status(ctx, runId) -> {approval: pending_approval|approved|changes_requested|withdrawn|not_available}` read from the 006 result `approval` field written by the 010 save and approval hook; download and share purposes require `approved` and asset status `composed` with no open BLOCKER in the latest final verdict. The listing pack marks eligible assets `exportable` while approval is `pending_approval`, `changes_requested` or `approved`; when it is not yet `approved`, the web export flow first posts 010 `approve_by_export` with the method (`download`, `zip`, `share`), which records the seller's approval and seals the audit records, and only then requests the link. Until 010 lands, the default approval is `pending_approval` and no approval can be recorded, so exports stay locked.
- **Rationale**: Clarification Q2 (user, 2026-09-30: the seller's explicit download, ZIP or share action is her approval); constitution V (v2.0.1).
- **Alternatives**: Separate "Setujui" step before export (rejected by the user on 2026-09-30); 009 recording the approval itself (duplicates 010).

## R20. Events and timeline

- **Decision**: Two additive event types on the 001 envelope: `composer.asset_ready {channelId, composedAssetId, status: composed|blocked|missing, width, height, bytes, format, reasonCode?}` and `composer.completed {composed, missing, blocked, catalogVersion}`; `agent.step` gains phase values `compose.plan`, `compose.render`, `compose.encode`, `compose.recompose`. The 006 timeline renderer registry gets two renderers (thumbnail via a read link fetched by Server Action on demand).
- **Rationale**: 001 additive event rule; FR-056.
- **Alternatives**: Reuse `run.progress` only (no per-asset status in the timeline).

## R21. Performance budget

- **Decision**: Per channel on 1 vCPU: crop and resize 60 ms, grade 150 ms (LUT at 1080x1920 via NumPy), typeset 80 ms, encode with quality search 200 ms (up to 6 encodes), metadata 10 ms, Content Safety about 400 ms (network, run concurrently with 4 in flight). 8 channels about 4 s CPU plus network, well under SC-006 (20 s p95). Channels are composed in a thread pool of 2 (the api replica has 1 vCPU and also serves SSE).
- **Rationale**: SC-006; 00-conventions api sizing.
- **Alternatives**: Separate compose worker (new container app).

## R22. Testing strategy

- **Decision**: PR without Azure: contract tests (catalog schema and cross-field lint, 006 seed preservation, composed-asset-input validation of Composer output fixtures, validate-channel-spec schemas, MCP schema no-`anyOf` lint, event patch merge, OpenAPI snapshot), a small deterministic Composer golden test on fixture images (exact sizes, caps, safe zones, contrast, metadata read-back, zero overlays on overlay-free packs; pixel hash stability), CH evaluator fixtures, cross-tenant tests (listing pack, links, ZIP, validation with foreign refs). Real Azure (`dev`): live test composing from one existing candidate (no new image call) with Content Safety; the 006 Playwright happy path extended to open the listing pack (still 1 image run).
- **Rationale**: Constitution XIII (minimal tests, contract tests on every PR, no mock mode).
- **Alternatives**: Broad unit suites (not required).

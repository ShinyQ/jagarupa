# Feature Specification: Composer and Channel Export

**Feature Branch**: `009-composer-and-channel-export`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Composer and channel export. Pillow-based Composer renders all exact text (headline, price, CTA, legal footers LF-xx incl. 'berizin dan diawasi oleh Otoritas Jasa Keuangan', registration numbers, disclaimers), logo placement per brand rules, halal mark only if certified (official asset), co-brand layouts (bank + merchant), brand fonts (OFL), palette, post-processing (LUT, grain, vignette, sharpen) and fix:post operations from Guardian; contrast (WCAG) checks and OCR diff handoff to final gate. Channel packs as versioned YAML source of truth (size, ratio, max file size, format, overlay allowed, safe zones, text-area rules, prohibited content, verified flag, real-photo-only flag) for Shopee, Tokopedia/TikTok Shop, Lazada, Blibli, Google Merchant, Instagram (feed default 4:5 1080x1350 with text inside 3:4 grid crop), Facebook, WhatsApp Status 9:16, TikTok, ShopeeFood/GoFood/GrabFood (never generate: crop/relight real photo only). Marketplace main images Mode A: cutout on white 1200x1200 JPEG under 2 MB, no text/logo/price/badge, no model call. Crops per pack from generated master sizes; JPEG quality fitting under size cap; EXIF GPS/camera strip but keep C2PA and IPTC DigitalSourceType; CH-xxx checks published for Guardian. Listing pack export UI: preview per channel with safe-zone overlay, download zip, share to WhatsApp via Web Share API with files and wa.me fallback, marketplace upload guidance. validate_channel_spec service (exposed via MCP in 011). Out of scope: approval gate itself (010), MCP server (011)."

## Overview

The Composer turns the chosen campaign image into finished, channel-ready files. Everything that must be exact (headline, price, call to action, legal footers, registration numbers, required disclaimers, the logo and the halal mark) is typeset or placed in code, never drawn by an image model. Each file is cut from the generated master at the exact size of its channel, graded with the brand's photo style preset (LUT, vignette, sharpening, grain in post), laid out inside the channel's safe zone, checked for contrast, encoded under the channel's file-size cap and stamped with AI provenance metadata while personal metadata (GPS, camera) is removed. The composed assets, with a precise layout record, go to the final gate of the Brand Guardian (007), which proves the typeset text by OCR and runs the channel checks CH-001 to CH-027 that this feature publishes.

Channel rules are data: the versioned channel pack catalog seeded by feature 006 is extended here into the full output contract from doc 09 (32 platform placements plus the bank formats from the brand book): size, ratio, minimum size, file-size cap, formats, whether overlays are allowed, safe zones, text-area limit, prohibited content, generation mode (generate, cutout on white, real photo only), confidence and verified flag, upload guidance. Marketplace main images use Mode A (the seller's real product cutout on white, no model call, no overlays). Food delivery placements never use generated pixels: only crop and light correction of the seller's real photo.

Sellers and bank reviewers see a listing pack per run: a preview per channel with an optional safe-zone overlay, file facts and check status, download per file or as one ZIP, share to WhatsApp from the phone (system share sheet with files, `wa.me` link as fallback) and step-by-step upload guidance for each marketplace. Downloads and sharing unlock only after human approval (feature 010). A `validate_channel_spec` service checks any image against a pack; feature 011 exposes it as an MCP tool.

Depends on: feature 001 (tenancy from the session, roles, run lifecycle and events envelope v1, tenant-scoped blob paths and 15-minute per-blob read links, audit entries, error envelope, i18n, seller PWA and console shells, demo policy in `internalFetch`), feature 002 (`dev` environment, Blob containers `assets`, `raw-generations`, `cutouts`, `library`, `brandkits` with CORS `GET, HEAD` from the web origin, Content Safety endpoint, Vision Read OCR in East US), feature 003 (LibraryAsset v1: originals, working copies, cutouts and masks, consent tags, safety status, quality band), feature 004 (resolved Brand: logo variants, palette with approved contrast pairs, typography from the OFL whitelist with vendored font files, style presets with LUT recipes, regulated profile with halal certificates and registrations), feature 005 (generation provenance summary, raw generations with C2PA manifests, IPTC marker on working copies), feature 006 (Composer hook `ComposerHook.compose(ctx, candidate, copy, brand, channels, post_fixes)`, campaign result `composedAssetIds`, copy pack with typed placeholders, generation masters per ratio, `channel_packs.yaml` seed with `channelId`, `tiers`, `labelKey`, `ratio`, `genRequest`, `safeZone`, `generationMode`, `version`, and the rule that non-generative channels skip the image step), feature 007 (final gate consuming `composed-asset-input.v1`, `post` findings routed to the Composer without a loop, at most one re-compose cycle, `guardian_gates.yaml`), feature 008 (required disclaimers with exact filled strings and placements, composition directives `halal_mark`, `registration_text`, `ai_label`, `specimen_on_money`, `no_regulator_logo`, official halal mark file, `RulesHook.channel_checks` delegating to a channel pack provider registered here, CH-mapped rules delegated to 009, channel pack references `channel/*` left unresolved until this feature).

Sources of truth: `docs/research/business/09-channel-image-specs.md` (summary table, generation plan, `channel_packs` YAML, CH-001 to CH-027, 12 open items), `docs/research/technical/19-auto-brand-kit-and-umkm-flow.md` sections 2.2 and 3 to 4 (Mode A, JPEG quality search, share-to-WhatsApp), `docs/research/technical/20-anti-ai-slop.md` techniques 9 and 11 to 16 and 28 (negative space, typeset text, LUT, grain, vignette, sharpening, composite physics, fix in post), `docs/research/assets/brand-book-spec.md` sections 2, 3.5, 4, 7, 8 and 10 (logo rules, contrast pairs, typography, layout, bank channel specs, LF-01 to LF-10), `docs/research/technical/10-foundry-image-models.md` (C2PA options), `docs/research/business/07-umkm-segment.md` and `08-differentiation.md` (listing pack, WhatsApp share, co-brand), `docs/research/99-synthesis.md` (C15, C21, L7, L16, scope table), `docs/architecture/overall-flow.md` diagrams 2 and 3, `docs/deployment/00-conventions.md`, constitution v1.0.0.

### Terms

- **Channel pack**: one placement on one platform (for example Shopee main image, Instagram feed 4:5, WhatsApp Status) with its output rules; identified by the 006 channel id (for example `shopee_main`, `ig_feed_4x5`) and grouped into published pack groups referenced by brands (`channel/marketplace-id`, `channel/meta`, `channel/whatsapp`, `channel/food-delivery-id`, and new groups for TikTok, Google Merchant and enterprise social formats).
- **Generation mode**: `generate` (scene generated around the real product), `cutout_on_white` (Mode A: the real product cutout on white, no model call), `real_photo_only` (the seller's real photo, only crop and light correction).
- **Master**: a generated and composited base image at one generation ratio (006), from which the Composer crops channel sizes.
- **Composed asset**: one finished file for one channel pack, with its layout record, applied grade, post fixes, safety result and metadata.
- **Layout record**: the list of boxes the Composer placed, by role (headline, subhead, price, CTA, footer, disclaimer, badge, halal mark, logo, product), with exact text, font size in pixels and measured contrast.
- **Safe zone**: the margins (top, bottom, left, right in pixels) inside which all overlays must stay, the union of the pack's zone and any stricter brand layout margin.
- **Post fix**: a deterministic Composer operation requested by a Guardian finding marked `fix: post` (for example saturation pull-back, re-apply brand grade, add grain, re-paste the original product cutout, re-layout a footer, re-encode).
- **Listing pack**: all composed assets of one run, previewed and exported together with captions and upload guidance.
- **Co-brand layout**: a bank asset that features a partner merchant: the bank logo as the only primary logo, the merchant's logo as a secondary mark, the merchant's real product, and the bank's legal footer.

## Clarifications

### Session 2026-09-30

- Q: Where do the merchant's logo and product photos come from in a bank co-brand asset? → A: From the bank tenant's own library, uploaded as partner brand assets (partner name, logo, product photos) with a recorded usage permission (who granted it, when, optional evidence file); the Composer never reads another tenant's data, and co-brand layouts are available to enterprise tenants only (assumed, pending user review).
- Q: Can composed assets be downloaded or shared before human approval? → A: No. Previews, file facts and check results are visible as soon as composition ends, but per-file download, ZIP download and share unlock only when the approval status from feature 010 is `approved`; until 010 is installed the export actions stay locked with an explanation (assumed, pending user review).
- Q: How is C2PA provenance kept when the Composer writes a new file? → A: Every composed file that contains generated pixels carries IPTC `DigitalSourceType` (`compositeSynthetic` for composites, with an "AI generated" description) and an XMP reference to its lineage record; the original signed C2PA manifest stays unmodified on the raw generation in `raw-generations` and is linked from the composed asset's lineage; re-signing composed files with our own C2PA certificate is pilot scope; Mode A and real-photo files carry no AI marker (assumed, pending user review).
- Q: What happens when text does not fit its area at the minimum allowed size? → A: The Composer never truncates, paraphrases or shrinks text below the minimum: the headline may shrink to its minimum size and wrap to at most 2 lines, then it is flagged MAJOR (`CMP-TXT-01`, fix `rewrite`, shorter headline needed); a required disclaimer or legal footer that cannot fit inside the safe zone at its minimum size is BLOCKER (`CMP-TXT-02`) and the asset is not exportable until resolved; legal text is never moved to the caption only (assumed, pending user review).
- Q: Who runs image Content Safety analysis on composed assets? → A: The Composer runs one image Content Safety analysis per composed asset (JPEG copy within service limits) and supplies the result in the composed-asset input; if the analysis fails after one retry the asset carries no safety result and the final gate fails closed as defined in 007 (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Campaign image becomes exact, on-brand social assets with typeset text (Priority: P1)

Bu Sari's keripik campaign has a picked and passed image (006, 007) and approved Bahasa copy (headline, price placeholders, CTA) plus the label "Dibuat dengan AI" and the P-IRT number from 008. She selected Instagram feed and WhatsApp Status. The Composer cuts a 1080x1350 file and a 1080x1920 file from the generated masters, applies her brand preset `pagi_di_warung` (warm LUT, light vignette, restrained sharpening, fine grain after resize), and typesets the headline in her brand headline font, the price "Rp25.000" from the brief field, the CTA, the registration text and the AI label in her palette, all inside the safe zones: for Instagram inside the central 3:4 grid crop so the profile grid never cuts them, for WhatsApp Status clear of the top 200 px and bottom 250 px. Her logo sits top-left in its clear space; the official halal mark appears because her keripik has a valid certificate. Every text box is contrast-checked against the real pixels behind it and gets a flat plate from her palette when needed. The files go to the final gate with a layout record the Guardian uses for the OCR diff.

**Why this priority**: This is the core promise: exact text and logos typeset in code on a crafted, on-brand image (constitution VI, VII). Without it no campaign output is usable.

**Independent Test**: On `dev`, run a UMKM campaign with Instagram feed 4:5 and WhatsApp Status selected (1 image run); verify two composed files at exactly 1080x1350 and 1080x1920, every text string equal to the approved copy and required disclaimers, all overlay boxes inside the effective safe zones, legal text contrast at least 4.5:1, a valid `composed-asset-input.v1` record per asset, and a final gate verdict that is not `not_evaluated`.

**Acceptance Scenarios**:

1. **Given** approved copy with a price placeholder and a brief price of 25000, **When** composing, **Then** the price is rendered as "Rp25.000" from the brief field (Indonesian format) and no number is ever taken from model-written text.
2. **Given** an Instagram feed 4:5 pack, **When** composing, **Then** all text, logo and halal mark boxes lie inside the pack safe zone (68, 68, 88, 88 px), which keeps them inside the central 3:4 grid crop.
3. **Given** a WhatsApp Status pack, **When** composing, **Then** no overlay box intersects the top 200 px or the bottom 250 px.
4. **Given** a text box whose background pixels give contrast below 4.5:1 for legal or body text (3:1 for large headlines), **When** contrast is measured, **Then** the Composer switches to an approved text and background pair from the brand palette and places a flat solid plate behind the text (no blur, shadow or gradient), and the measured ratio is recorded in the layout record.
5. **Given** a product whose halal certificate is valid and a `halal_mark` directive from 008, **When** composing a pack that allows overlays, **Then** the official halal mark file is placed unaltered at no less than its minimum size; **Given** no directive, **Then** no halal mark appears on any asset.
6. **Given** the brand's default style preset, **When** composing, **Then** the grade is applied to the photo layer in the order LUT grade, vignette, sharpening, grain after the final resize, never sharpening after grain, and text and logo layers are placed on top without grain.
7. **Given** the brand has no uploaded logo (wordmark from 004), **When** composing, **Then** the wordmark image is placed under the same logo rules.

---

### User Story 2 - Marketplace main image in Mode A: real product on white, no model call (Priority: P1)

Bu Sari also selected Shopee main and Tokopedia main. For these placements no image model is called: the Composer takes the real product cutout from her library, centres it on pure white at the pack's product fill (for example 70 to 90% for Shopee), adds a soft code shadow, and exports a 1200x1200 JPEG under the size cap. No text, logo, price, badge, sticker or border is added, even if her copy has a headline. The file carries no AI marker because no pixel was generated.

**Why this priority**: The marketplace main image is the most used output for UMKM sellers and the most rule-sensitive (cover images must be text-free). Mode A is also the cheapest and 100% faithful output (constitution IV, synthesis C15).

**Independent Test**: Run a campaign with only `shopee_main` and `tokopedia_main` selected; verify 0 image model calls and 0 image credits, two 1200x1200 JPEGs each under the cap, border band mean at least 250 on every channel, product fill within the pack range, empty overlay layer log, and SSIM at least 0.95 between the product region and the original cutout.

**Acceptance Scenarios**:

1. **Given** a run whose only channels are marketplace main placements, **When** it executes, **Then** no image generation is requested and the composed files are built from the product cutout only.
2. **Given** a pack with `overlays_allowed: false`, **When** composing, **Then** the layout record contains only the product box, and headline, price, CTA, logo, halal mark and AI label are skipped for that asset with the reason recorded.
3. **Given** a cutout whose bounding box fills 50% of the frame, **When** composing a pack with product fill 70 to 90%, **Then** the product is scaled to the pack's target fill without upscaling the source more than 1.25x; if that is not possible, the asset is produced at the best allowed fill and flagged MAJOR `CH-008` with a retake tip.
4. **Given** a composed Mode A file, **When** metadata is read back, **Then** GPS and camera EXIF are absent and no AI `DigitalSourceType` marker is present.
5. **Given** a product without a ready cutout, **When** the run is planned, **Then** the Mode A asset is reported as missing with reason `cutout_missing` and the rest of the listing pack is still composed.

---

### User Story 3 - Listing pack preview, download, share to WhatsApp and upload guidance (Priority: P1)

After the run, Bu Sari opens "Paket Listing" on her phone. Each channel shows a preview at its real aspect, a toggle "Tampilkan area aman" that draws the safe zone and platform crops (Instagram grid 3:4, story UI bands) as flat outlines, file facts (size in pixels, KB, format), the check status in plain Bahasa and the advice label when the channel's spec is unverified. Once the result is approved (010), she taps "Unduh semua" to get one ZIP with every file named by channel and a captions file, or "Bagikan ke WhatsApp" to open the system share sheet with the selected files and the caption. On a browser without file sharing she gets the files downloaded and a WhatsApp link with the caption text. For Shopee and Tokopedia she opens "Cara upload" with numbered steps ("Buka Seller Centre > Produk > Tambah Produk > Foto Utama: pilih shopee_main.jpg").

**Why this priority**: Distribution is where the seller gets value; the synthesis lists marketplace export and share-to-WhatsApp as Must (UMKM). It closes the demo loop on a phone.

**Independent Test**: With an approved run on `dev`, open the listing pack on a mobile Chromium and a desktop browser: verify previews and safe-zone overlays for every channel, ZIP contents and file names, share sheet with files on mobile, the `wa.me` fallback on desktop, upload guidance for each marketplace channel, and that the same actions are locked for an unapproved run and return not found for another tenant's run.

**Acceptance Scenarios**:

1. **Given** a run with composed assets, **When** the listing pack opens, **Then** one card per channel shows the preview, file facts, check status and, for packs with `verified: false`, the label "Spesifikasi belum diverifikasi di Seller Centre".
2. **Given** the safe-zone toggle is on, **When** viewing an Instagram 4:5 asset, **Then** the pack safe zone and the 3:4 grid crop are drawn as flat 1 px outlines over the preview without changing the file.
3. **Given** approval status `approved`, **When** "Unduh semua" is tapped, **Then** a ZIP is produced with files named `<channelId>.<ext>`, a `caption_id.txt` (and `caption_en.txt` when English was selected) containing captions with the required disclaimers that apply to captions, and a `README_upload.txt` with the upload steps, delivered through a short-lived per-file link.
4. **Given** a phone browser that can share files, **When** "Bagikan ke WhatsApp" is tapped, **Then** the system share sheet opens with the selected image files and the caption text; **Given** a browser that cannot share files, **Then** the selected files download and a `wa.me` link opens with the caption text.
5. **Given** approval status other than `approved`, **When** the listing pack opens, **Then** previews are visible but download, ZIP and share actions are disabled with the reason "Menunggu persetujuan".
6. **Given** a channel whose composed asset has an open BLOCKER finding, **When** the listing pack opens, **Then** that asset is shown as not exportable with the reason and excluded from the ZIP and share.
7. **Given** Instagram feed, **When** the user asks for the 3:4 1080x1440 variant, **Then** it is offered only as "unduh untuk upload manual" because it cannot be published through the platform API (CH-027).

---

### User Story 4 - Channel packs are the versioned output contract and CH checks reach the Guardian (Priority: P2)

An operator updates the Shopee cover file-size cap after checking Seller Centre. She edits the channel pack catalog (the same file seeded by 006), bumps its version and deploys; no code changes. New runs use the new version, record it on every composed asset, verdict and audit record, and old runs keep the version they used. The Guardian's final gate asks the rules hook for channel checks; the channel pack provider registered by this feature evaluates CH-001 to CH-027 for each composed asset and returns results with rule ids, evidence and fix routes, so channel gates are no longer `not_evaluated`. Brand pack references such as `channel/marketplace-id@1` now resolve.

**Why this priority**: Constitution III and VIII: channel rules are data and the single output contract. It enables every other story but can be validated on its own with fixtures.

**Independent Test**: Validate the catalog against its frozen schema in CI (without Azure); on `dev`, feed prepared compliant and non-compliant images (wrong size, text on a main image, phone number, QR code, border, oversize file, missing IPTC on a generated file) through `validate_channel_spec` and through the final gate, and verify each expected CH id with severity and evidence; check that resolved brands report `channel/*` references as resolved.

**Acceptance Scenarios**:

1. **Given** the catalog file, **When** CI runs, **Then** it validates against the frozen schema, every channel id is unique and matches the 006 id pattern, every 006 seed entry is still present with unchanged seed values, every `genRequest` has both edges divisible by 16 and within 655,360 to 8,294,400 pixels, and generation mode agrees with the platform AI rule (`none` means `real_photo_only`).
2. **Given** a composed asset of the wrong size, **When** channel checks run, **Then** `CH-001` fails as BLOCKER with expected and actual size.
3. **Given** a Tokopedia main image with a phone number or a QR code in the pixels, **When** channel checks run, **Then** `CH-010` or `CH-011` fails as BLOCKER with the region.
4. **Given** a food delivery asset whose lineage shows a generated pixel source, **When** channel checks run, **Then** `CH-019` fails as BLOCKER.
5. **Given** a new catalog version is deployed, **When** a new run composes, **Then** the new version is recorded on its composed assets and a run started before the deploy keeps its snapshotted version.
6. **Given** a brand whose kit references `channel/meta@1`, **When** rules resolve (008), **Then** the reference reports `resolved: true` with the group version used.
7. **Given** any image and a channel id, **When** `validate_channel_spec` is called, **Then** it returns per-check results (pass, fail, not_applicable, not_evaluated) with severities and a summary, without storing the image or exposing another tenant's data.

---

### User Story 5 - Food delivery placements only improve the seller's real photo (Priority: P2)

Bu Sari sells keripik on GoFood and ShopeeFood. For these channels JagaRupa never generates or replaces anything: it takes her real photo from the library, straightens and crops it to the pack ratio (4:3 for GoFood, 1:1 720x720 for ShopeeFood menu), corrects exposure and white balance, resizes and encodes it under the tight caps (500 KB and 300 KB). No text, logo, grain, LUT or vignette is added (the ShopeeFood outlet card may carry her logo only when food is visible).

**Why this priority**: Food delivery platforms ban AI images; this is a positioning point ("we improve your real food photo, we never fake dishes") and a hard rule (constitution IV).

**Independent Test**: Run a campaign with only food delivery channels selected; verify 0 image calls, lineage with only crop, rotate, exposure, white balance and resize operations, sizes and caps per pack, and CH-019 and CH-022 results.

**Acceptance Scenarios**:

1. **Given** only food delivery channels, **When** the run executes, **Then** no image generation, background replacement or inpainting is requested and 0 image credits are charged.
2. **Given** a ShopeeFood menu pack (720x720, 300 KB), **When** exporting, **Then** the file is exactly 720x720 and at most 300 KB after the quality search.
3. **Given** a real photo whose dish touches the frame edge in the target ratio, **When** cropping, **Then** the crop keeps the whole dish when possible, else the asset is flagged MAJOR `CH-022` with a retake tip ("foto ulang, sisakan ruang di sekitar piring").
4. **Given** a photo with a hand or face detected in the frame, **When** checks run, **Then** `CH-022` is flagged for the menu packs.
5. **Given** a real photo too small for the pack's minimum size without upscaling more than 1.25x, **When** planning, **Then** the asset is reported missing with reason `source_too_small` and a retake tip.

---

### User Story 6 - Guardian post fixes are applied by the Composer without spending a loop (Priority: P2)

The Guardian flags the picked image for candy saturation (`SLP-C02`) and a slightly drifted product color (`SLP-C09`), both `fix: post`. The Composer pulls saturation back, re-applies the brand grade and re-pastes the original product cutout with color match and contact shadow before cropping and typesetting. At the final gate, a bank footer is found cut off (`REG-OJK-01`, fix `post`): the engine calls the Composer once more; it re-lays out the footer strip inside the safe zone at the minimum size and the second final gate passes.

**Why this priority**: Fix in post keeps cost and latency down (doc 20 technique 28) and is how 007 routes cheap issues; it depends on stories 1 and 2 being in place.

**Independent Test**: Invoke the Composer hook on `dev` with a candidate and prepared `post` findings for each supported operation; verify each operation is applied and listed in `postFixesApplied`, unsupported rule ids are reported and not silently ignored, and a recompose after a final-gate footer finding places the footer correctly.

**Acceptance Scenarios**:

1. **Given** post findings for saturation, grade drift, noise floor or halo, **When** composing, **Then** the mapped operations (saturation pull-back, re-apply brand LUT, add grain, reduce sharpening) are applied and the rule ids appear in `postFixesApplied`.
2. **Given** a post finding for product fidelity (`SLP-C09`, `PROD-01`), **When** composing, **Then** the original cutout is re-pasted at the recorded placement with color match, feathered edge and contact shadow before any crop.
3. **Given** a final-gate post finding on a footer, logo or text box, **When** the re-compose runs, **Then** only the layout of the affected assets changes, the image is never regenerated and no loop is consumed.
4. **Given** a post finding whose rule id has no operation in the post-fix catalog, **When** composing, **Then** it is recorded as not applied (INFO `CMP-FIX-01`) and remains open for the final gate.

---

### User Story 7 - Bank assets carry exact legal footers, logo rules and co-brand layouts (Priority: P2)

Rina (Marketing, Bank Nusantara Prima) runs a Tabungan Prima Muda promo for Instagram feed square, story and the web hero banner. The Composer places the approved bank logo top-left at 22 to 30% of the canvas width with 1X clear space, the headline in Plus Jakarta Sans, the rate as "3,5% p.a." from the brief, and the footer strip in Indigo Tarum with Putih Kapas text in Inter at no less than the channel minimum (22 px feed, 26 px story, 18 px banner): LF-01 "PT Bank Nusantara Prima Tbk berizin dan diawasi oleh Otoritas Jasa Keuangan serta merupakan peserta penjaminan Lembaga Penjamin Simpanan." and LF-08 "Visual dibuat dengan bantuan AI." right-aligned. No OJK or LPS logo is ever placed. For a QRIS promo featuring the merchant Bu Sari, a co-brand layout adds her logo as a smaller secondary mark next to "bersama" and her real product, while the bank logo stays the only primary logo.

**Why this priority**: The enterprise demo moment ("same engine, the bank") depends on exact OJK text; co-brand is a Should in the synthesis and can be cut last.

**Independent Test**: With the bank demo tenant on `dev`, compose from a prepared candidate and the 008 bank copy rules for three formats and one co-brand layout; verify exact footer strings, font families and minimum pixel sizes, contrast of footer text at least 4.5:1, one primary bank logo with clear space, absence of regulator logos, and the partner mark placement.

**Acceptance Scenarios**:

1. **Given** required disclaimers LF-01 and LF-08 from 008, **When** composing any bank asset, **Then** both strings appear verbatim in the footer strip, in Bahasa Indonesia, at no less than the channel's legal minimum pixel size, with contrast at least 4.5:1.
2. **Given** English is selected, **When** composing, **Then** the English lines appear only as a supplement after the Bahasa lines, never alone.
3. **Given** a brand logo rule (position, size range, clear space, approved color version for the background), **When** composing, **Then** the logo is placed accordingly, never stretched, rotated, recolored or cropped; on a busy background the brand plate rule is used.
4. **Given** a co-brand brief with a partner merchant whose usage permission is recorded, **When** composing, **Then** exactly one primary bank logo and one secondary partner mark appear, each with its clear space, and the partner product comes from the partner assets in the bank tenant's library.
5. **Given** a co-brand brief whose partner has no recorded usage permission, **When** the run is planned, **Then** the co-brand layout is refused with a clear reason before any image call.
6. **Given** a `specimen_on_money` directive, **When** the composed asset is produced, **Then** the directive is passed to the final gate for vision verification and the Composer adds no money imagery itself.

---

### Edge Cases

- A channel needs a ratio the run did not generate (for example 1.91:1 link image from a 9:16 master): the Composer crops from the master that contains the product safe box and fits within a 1.25x upscale; if none fits, the asset is reported missing with reason `no_compatible_master`, never stretched or padded with invented pixels.
- The JPEG quality search reaches quality 60 and the file is still over the cap (for example 300 KB ShopeeFood with a busy photo): the Composer tries chroma subsampling and progressive encoding; if still over, `CH-003` fails as BLOCKER and the asset is not exportable; the size is never reduced below the pack dimensions.
- PNG is the only accepted format for a pack or the user asks for PNG: the Composer writes PNG only when the pack lists it and the file fits the cap, else JPEG.
- Copy contains a line break, emoji or characters missing from the brand font: text uses the brand font with the legal font as glyph fallback; emoji are never rendered on images; unsupported glyphs are flagged `CMP-TXT-03` (MINOR) and replaced by nothing, never by boxes.
- The approved copy for an overlay-free pack contains a price: the price is not rendered on that pack and appears only in the caption.
- A pack allows overlays but its text-area limit (for example 20% for marketplace gallery) would be exceeded by the headline, price, CTA and footer: optional elements are dropped in a fixed priority (subhead, then CTA, then badge) before the headline; required disclaimers and legal text are never dropped; if still over, `CH-014` is flagged.
- The brand logo is low resolution for a large format (web hero banner): the logo is never upscaled beyond its source; if below the brand minimum size the asset is flagged MAJOR (`CMP-LOGO-01`).
- The halal certificate expires between run start and composition: the Composer re-checks validity on the composition date and skips the halal mark with INFO `CMP-HAL-01`; the final gate treats the missing mark as expected.
- The run's channel pack catalog version is no longer deployed during a re-compose: the re-compose uses the snapshotted version kept with the run.
- The seller deletes the product photo after composition: already composed assets remain in the listing pack; a re-compose that needs the deleted cutout fails with `SOURCE_ASSET_DELETED`.
- Web Share is available but the user cancels the share sheet: nothing is recorded as shared; no retry loop.
- A demo session opens the listing pack: previews and read links work (reads); the demo policy is unchanged.
- The same run is exported twice: the ZIP is rebuilt only when composed assets changed (content hash), otherwise the stored ZIP is reused.
- Food delivery photo taken in portrait for a 4:3 pack: rotation uses EXIF orientation before cropping; no content-aware fill.
- A bank asset needs a terms URL or QR code next to "Syarat dan ketentuan berlaku" (LF-02): allowed only on packs whose `allowedExceptions` include `url` or `qr_code` (enterprise social formats); on marketplace and catalog packs the URL stays in the caption only.
- Instagram carousel: every card uses the first card's ratio (4:5 default); mixed ratios are not offered.
- A marketplace gallery asset is requested with a promo badge in the brief: badges use only neutral wording; fake platform badges ("Star Seller", "Mall", "Gratis Ongkir", "Official Store") are never rendered (`CH-013`).

## Requirements *(mandatory)*

### Functional Requirements

**Channel pack catalog**

- **FR-001**: The system MUST keep one versioned channel pack catalog, the file seeded by 006, extended additively: every 006 seed entry and field stays with its value, and each pack gains platform, placement, width, height, minimum width, maximum file size, formats, background rule, product fill range, overlays allowed, text maximum area percent, safe zone, prohibited content, platform AI rule (`none`, `packshot_only`, `full`, `full_with_disclosure`, `full_with_metadata`), generation request, post operation, maximum count, API publishable flag, source ids, confidence (`Official`, `Official-edu`, `Secondary`, `UNVERIFIED`), verified flag, checked date, legal text minimum pixel size, upload guidance key and pack group.
- **FR-002**: The catalog MUST contain all doc 09 placements (Shopee main, gallery, gallery 3:4, variant, decoration banner; Tokopedia and TikTok Shop main, gallery, variant, description, shop banner, with `tokopedia_main` and `tiktokshop_main` kept as separate selectable channels sharing one spec; Lazada main and gallery; Blibli main; Google Merchant product; Instagram feed 4:5, 3:4 app-only, 1:1, 1.91:1, story or reel cover; Meta catalog; Facebook feed 4:5, link 1.91:1, story; WhatsApp Business catalog and Status; TikTok vertical; ShopeeFood menu, outlet card, banner; GoFood menu; GrabFood menu and banner) and the enterprise formats of the brand book (social feed 1:1 and 4:5, social story 9:16, social link 1.91:1, web hero banner, and the 006 seeded web banner 16:9), with doc 09 and brand book values.
- **FR-003**: Catalog defaults MUST include color space sRGB, export format JPEG, export target 1900 KB, JPEG quality search range 90 to 60, metadata to keep (IPTC `DigitalSourceType`, lineage reference) and to strip (GPS, camera EXIF, owner name), and the list of content prohibited on every channel (phone, WhatsApp number, email, URL, QR code, social handle, other platform logo or name, fake platform badge); a pack may list `allowedExceptions` (only `url` and `qr_code`, used by enterprise social formats so the terms URL or QR required with LF-02 can appear), and CH-010 and CH-011 activate from the defaults plus the pack's own prohibitions minus its exceptions.
- **FR-004**: Each pack MUST belong to one pack group (`channel/marketplace-id`, `channel/meta`, `channel/whatsapp`, `channel/food-delivery-id`, `channel/tiktok`, `channel/google-merchant`, `channel/enterprise-social`) with its own integer version, so that brand references such as `channel/marketplace-id@1` resolve through the channel pack provider registered for 008.
- **FR-005**: The catalog MUST be validated in CI against a frozen, flat JSON Schema (no `anyOf`, `oneOf`, `allOf`) with cross-field checks: unique ids matching the 006 channel id pattern, 006 seed values unchanged, generation request edges divisible by 16 within the engine pixel limits, `generationMode` consistent with the platform AI rule (`none` requires `real_photo_only`; `packshot_only` requires `cutout_on_white`), safe zone smaller than the canvas, overlays-free packs with text maximum 0, and every upload guidance key present in both message files.
- **FR-006**: Changing any pack value MUST require only a catalog edit, a version bump and a deploy, never a code change; each run MUST snapshot the catalog version and pack group versions it uses and every composed asset, final gate verdict and audit record MUST cite them.
- **FR-007**: Packs whose `verified` flag is false MUST show the advice label ("Saran, bukan kepastian hukum" / "Advice, not legal clearance") and the note that the spec is not yet confirmed in the platform's seller centre, wherever the pack's requirements or check results are displayed.
- **FR-008**: The catalog MUST record the 12 open verification items of doc 09 against the packs they affect, so an operator can see which values need a logged-in seller account.

**Composition pipeline**

- **FR-009**: The system MUST implement the 006 Composer hook and register it at api startup, replacing the default; for each selected channel it MUST produce one composed asset or a missing entry with a coded reason (`cutout_missing`, `source_too_small`, `no_compatible_master`, `source_asset_deleted`, `compose_failed`), and a hook failure MUST leave the run outcome `partial` as defined by 006.
- **FR-010**: For `generate` packs, the Composer MUST derive each channel file from the run's generation masters by centre-weighted crop that keeps the product box and the reserved negative space, then resize to the exact pack size; it MUST NOT upscale the source by more than 1.25x and MUST NOT pad, stretch or invent pixels.
- **FR-011**: For `cutout_on_white` packs (Mode A), the Composer MUST place the real product cutout on the pack background (pure white `#FFFFFF` or plain neutral per pack rule) at the pack product fill target, add only a soft code-drawn contact shadow, make no model call, and add no text, logo, price, badge, sticker, border or AI label.
- **FR-012**: For `real_photo_only` packs, the Composer MUST use the seller's real library photo and apply only orientation, straighten, crop, exposure, white balance and resize; no generation, background replacement, inpainting, LUT, grain or vignette; overlays only where the pack allows them (ShopeeFood outlet card logo when food is visible).
- **FR-013**: Channel sizes MUST equal pack width and height exactly for every exported file.
- **FR-014**: The photo layer MUST be graded with the brand style preset chosen for the run (004 LUT recipe compiled to a 3D lookup table), then vignette, then at most one restrained sharpening pass, then luminance-only grain applied after the final resize; sharpening MUST never follow grain; presets marked flat or `real_photo_only` packs skip vignette and grain.
- **FR-015**: Overlays (plates, text, logo, halal mark, partner mark) MUST be drawn after grading, on top of the photo layer, and receive no grain or sharpening.
- **FR-016**: Composite-back refinements requested by post fixes (re-paste of the original cutout with Reinhard color transfer, feathered 1 px edge and contact shadow along the shot spec light direction) MUST be applied on the master before any channel crop.

**Typesetting and layout**

- **FR-017**: All text on images MUST be typeset by the Composer from exact sources: approved copy fields (headline, subhead, CTA), brief fields (prices, promo values, periods) formatted per locale ("Rp25.000", "3,5% p.a."; English "IDR 25,000", "3.5% p.a."), required disclaimers and directives from 008 (verbatim filled strings, registration text, AI label); the Composer MUST NOT alter, paraphrase, translate, truncate or re-case legal strings and MUST never take numbers from model-written text.
- **FR-018**: Fonts MUST come only from the brand typography (004 OFL whitelist, vendored files): headline, body and legal roles; legal text MUST use the legal font, never condensed or italic; ALL CAPS only for labels of at most 3 words.
- **FR-019**: Layout MUST follow data-driven templates per aspect class (square, portrait, story, landscape, banner) and role order (headline, supporting line, key number, CTA, legal footer), placing text in the shot spec's reserved negative space when present, on a 12-column grid with 5% outer margin of the shorter side and 1.5% gutter.
- **FR-020**: Every overlay box MUST lie inside the effective safe zone, which is the per-side maximum of the pack safe zone and the brand layout margins; for one vertical file serving several story channels, the union of their zones MUST be used unless the user picked one channel.
- **FR-021**: Text sizes MUST respect minimums: legal and disclaimer text at least the channel's legal minimum pixel size (brand book values for enterprise formats; catalog defaults for UMKM formats), and the headline at most 2 lines.
- **FR-022**: When text does not fit at the minimum size, the Composer MUST NOT truncate or paraphrase: the headline shrinks to its minimum and wraps to at most 2 lines, else MAJOR `CMP-TXT-01` (fix `rewrite`); a required disclaimer or legal footer that cannot fit inside the safe zone is BLOCKER `CMP-TXT-02` and the asset is not exportable.
- **FR-023**: For each text box the Composer MUST measure WCAG contrast against the actual rendered background (worst case over the box), require at least 4.5:1 for legal, disclaimer and body text and 3:1 for large headline text, and remediate in order: approved text and background pair from the brand palette, then a flat solid plate from the palette behind the text, then move to the footer strip; the final measured ratio MUST be recorded per box; remaining failures are flagged `CMP-CON-01` (BLOCKER for legal text, MAJOR otherwise).
- **FR-024**: When the pack text maximum area would be exceeded, optional elements MUST be dropped in the fixed order subhead, CTA, badge before the headline; required disclaimers and legal text are never dropped; if still exceeded, `CH-014` is flagged.
- **FR-025**: Elements not allowed on a pack (`overlays_allowed: false`) MUST be skipped entirely and recorded as skipped with the reason; prices and disclaimers then appear only in the caption.

**Logo, halal mark, directives and co-brand**

- **FR-026**: The logo MUST be the approved brand file (004 logo variant or wordmark) chosen for the background (full color on light, reversed on dark, mono when required), placed by the brand's logo rules (preferred corner, size range as a percent of canvas width, clear space, minimum size, exactly one primary logo) and never stretched, rotated, recolored, cropped, outlined or given effects; the logo is never sent to an image model.
- **FR-027**: On busy backgrounds (edge density or luminance variance above a threshold in the logo box) the Composer MUST use the brand plate rule (solid plate in a brand color with 1X padding) or the reversed variant, whichever meets contrast.
- **FR-028**: The halal mark MUST be placed only when 008 issues a `halal_mark` directive for the product and the certificate is still valid on the composition date, using the official mark file unaltered, at no less than its minimum size, only on packs that allow overlays; otherwise no halal mark appears and the skip is recorded.
- **FR-029**: The Composer MUST render `registration_text` and `ai_label` directives verbatim at their placements, MUST never place OJK or LPS logos or lookalike lettering, and MUST pass `specimen_on_money` and `no_regulator_logo` directives through to the final gate for vision verification.
- **FR-030**: Co-brand layouts MUST be available only to enterprise tenants and only when the brief names a partner whose partner brand assets (name, logo, product photos) are in the same tenant's library with a recorded usage permission (grantor, date, optional evidence); the layout places exactly one primary tenant logo, one smaller secondary partner mark with its own clear space and a joining label from i18n ("bersama"), the partner's real product via composite-back, and the tenant's legal footer; missing permission MUST refuse the co-brand layout before any image call with `COBRAND_PERMISSION_MISSING`.

**Encoding, metadata and provenance**

- **FR-031**: Each file MUST be encoded in sRGB in the pack format (JPEG by default), with a quality binary search from 90 down to 60 to fit `min(pack max file size, export target)`; if the file is still over the cap after chroma subsampling and progressive encoding, `CH-003` fails as BLOCKER.
- **FR-032**: Export MUST strip GPS, camera make and model, serial numbers, owner name and thumbnails from every file.
- **FR-033**: Every file containing generated pixels MUST carry IPTC `DigitalSourceType` `compositeSynthetic` (or `trainedAlgorithmicMedia` when no real pixels remain) with an "AI generated" description and an XMP reference to its lineage record; Mode A and real-photo files MUST carry no AI marker.
- **FR-034**: Each composed asset's lineage MUST link the raw generation whose original C2PA manifest is kept unmodified in `raw-generations` (005), the master, the library assets and cutouts used, the grade recipe, post fixes, catalog and group versions, fonts and logo variant; re-signing composed files with a C2PA certificate is pilot scope.
- **FR-035**: The Composer MUST read metadata back after writing and fail the asset (`CH-018` or `CMP-META-01`) when required markers are missing or forbidden metadata remains.

**Final gate handoff**

- **FR-036**: For each composed asset the Composer MUST produce a `composed-asset-input.v1` record (007) with asset reference, channel id, size, approved copy strings by role, required disclaimers with rule ids, layout boxes by role with exact text, font pixel size and measured contrast, logo box, product placement with cutout and mask references, grade recipe, safety result and `postFixesApplied`; every record MUST validate against the frozen schema.
- **FR-037**: The Composer MUST run one image Content Safety analysis per composed asset and attach the worst severity and categories; on failure after one retry the safety field MUST be omitted so the final gate fails closed (007).
- **FR-038**: Before handoff the Composer MUST run its own pre-flight using the same channel checks as the final gate for code-decided CH ids (size, file size, format, overlays, safe zone, text area, metadata) and fix what is fixable in code; pre-flight results are recorded but do not replace the final gate.
- **FR-039**: On a `composer_recompose` route (007), the Composer MUST re-compose only the assets with open `post` findings, apply the mapped operations, keep all other assets unchanged, and never request an image generation.

**Post fixes**

- **FR-040**: Post fixes MUST be mapped from rule ids to Composer operations by a versioned data catalog (for example `SLP-C01` and `SLP-C02` saturation pull-back, `SLP-C03` re-apply brand grade, `SLP-C05` reduce sharpening, `SLP-C06` add grain, `SLP-C09` and `PROD-01` re-paste cutout with color match, `REG-OJK-01`, `REG-OJK-05` and disclaimer rules re-layout footer at minimum size with contrast, `REG-OJK-04` and `BRD-UMKM-01` re-place logo, `CH-003` re-encode, `CH-005` and `CH-006` strip overlays, `CH-007` re-whiten background, `CH-008` rescale product, `CH-014` and `CH-015` re-layout, `CH-018` rewrite metadata).
- **FR-041**: Unknown or unsupported post fix rule ids MUST be recorded as not applied (INFO `CMP-FIX-01`) and left open for the final gate; post fixes MUST never consume a loop.

**Channel checks and validation service**

- **FR-042**: The system MUST register a channel pack provider for the 008 `RulesHook.channel_checks` that evaluates CH-001 to CH-027 per composed asset as defined in doc 09 section 9 (activation from pack fields, method code or vision, severity, mapping to MKT and AI rules), returning results with rule id, status, severity, evidence (expected and actual values, region), fix route and target, message key and verified flag.
- **FR-043**: CH checks decided by code (size, minimum size and upscale, file size, format and color space, OCR text area outside the product mask, overlay layer log and border detector, background band statistics, product fill, contact information patterns, QR and barcode detection, platform name lexicon, text area, safe zone, crop survival, Google promo lexicon, provenance read-back, lineage, packshot SSIM, image count and duplicates) MUST run in code; vision-decided parts (collage, logos of other platforms, fake badges, before and after panels, hands and faces on menus, variant match) MUST be handed to the 007 vision judge as instructions and never override code results.
- **FR-044**: CH rule metadata (titles, explanations for seller and console in Bahasa and English, fix hints, severities, thresholds) MUST be data in the catalog, registered in the 008 rule id registry as owned by 009, and mapped in `guardian_gates.yaml` so the final gate reports CH gates as evaluated.
- **FR-045**: A `validate_channel_spec` service MUST accept a channel id, an image reference owned by the caller's tenant (or image bytes up to the service limit) and an optional layout record, and return per-check results, the pack version and a summary (pass, fail with BLOCKER, fail with MAJOR, warnings), with a frozen, flat request and response schema that 011 exposes as an MCP tool unchanged; the service makes no model call, so vision-decided parts are returned as `delegated` and counted as not evaluated, and lineage checks are `not_evaluated` for raw bytes.
- **FR-046**: The validation service MUST NOT store submitted bytes, MUST take the tenant only from the caller context and MUST treat references to other tenants' images as not found.

**Listing pack and export**

- **FR-047**: The seller app and the console MUST show a listing pack per run with one card per channel: preview at the true aspect, channel label, file facts (pixels, KB, format), check status in plain language with rule ids for the console, advice label for unverified packs, missing entries with reason and retake tip, and captions per language.
- **FR-048**: A safe-zone overlay toggle MUST draw, on the preview only, the effective safe zone and the relevant platform crops (Instagram 3:4 grid crop, Reel-to-feed 1:1 crop, story UI bands, Meta catalog 80% centre) as flat 1 px outlines with labels, without altering the file.
- **FR-049**: Per-file download, ZIP download and share MUST be enabled only when the run's approval status (010) is `approved` and the asset has no open BLOCKER; otherwise they are disabled with the reason; previews are visible to every member allowed to read the run.
- **FR-050**: The ZIP MUST contain every exportable composed file named `<channelId>.<ext>`, caption files per selected language including the required disclaimers whose placement includes the caption, and an upload guide text; it MUST be stored in the tenant's asset path, reused while the content hash is unchanged, and delivered through a 15-minute per-blob read link.
- **FR-051**: "Bagikan ke WhatsApp" MUST use the device share sheet with the selected files and the caption when file sharing is supported, and otherwise download the files and open a `wa.me` link with the caption text only; no WhatsApp Business API is used.
- **FR-052**: Each marketplace, catalog and food delivery channel MUST offer upload guidance: numbered Bahasa and English steps from i18n keys referenced by the pack, which file goes into which slot, the count limits, and the unverified note when applicable.
- **FR-053**: Instagram 3:4 (1080x1440) MUST be offered only as a manual-upload download, never as the default feed export (CH-027).
- **FR-054**: Downloads and shares initiated in the app MUST be recorded as audit entries (run, channel ids, action `download`, `download_zip` or `share_started`, file content hashes, actor, time) without user free text.

**Records, events, tenancy and operations**

- **FR-055**: Composed assets MUST be stored under the tenant's `assets` path for the run and recorded per asset (id, run, candidate, channel id, size, bytes, format, content hash, generation mode, catalog and group versions, layout record, lineage, pre-flight and safety results, skipped elements, post fixes applied, status `composed`, `blocked`, `missing`), tenant-partitioned and readable only by the owning tenant.
- **FR-056**: The run MUST emit additive events on the 001 envelope: `composer.asset_ready` (channel id, composed asset id, status, file facts, no text or URLs) and `composer.completed` (counts composed, missing, blocked), and `agent.step` phases for composing; events carry references and i18n keys only.
- **FR-057**: The campaign result (006) MUST list composed asset ids, `composition: done` when every selected channel has a composed or missing entry, and missing channels with reasons.
- **FR-058**: The run audit record MUST include per composed asset: channel id, catalog and group versions, generation mode, lineage references, fonts and logo variant used, directives applied or skipped, post fixes applied, contrast results for legal text, safety result, metadata written and content hash.
- **FR-059**: Tenant identity MUST come only from the session; composed assets, listing packs, ZIPs, read links and validation of stored images MUST be indistinguishable from nonexistent for other tenants, and partner brand assets MUST never be read across tenants.
- **FR-060**: Demo sessions MUST be able to open listing packs and previews (reads); the demo mutation allowlist is not changed by this feature.
- **FR-061**: Composition MUST emit OTel spans with `jagarupa.*` attributes (tenant, tier, run, channel, generation mode, catalog version, asset status, duration, bytes, quality used) and counters for missing and blocked assets.
- **FR-062**: All UI copy (labels, reasons, upload guidance, advice labels, CH explanations) MUST live in the Bahasa and English message files or in catalog-referenced i18n keys; the UI MUST follow the Fluent 2 pure flat design system and anti-slop rules (no shadows, blur, gradients, sparkle icons or emoji as icons) on both surfaces.
- **FR-063**: Composition MUST be deterministic for the same inputs (candidate, copy, brand kit version, catalog version, post fixes): identical inputs produce identical pixels and layout records, except for the seeded grain, whose seed is derived from the run and channel ids.

### Key Entities

- **Channel Pack**: channel id, pack group and version, platform, placement, size and ratio, minimum width, file cap, formats, background rule, product fill, overlays allowed, text maximum area, safe zone, prohibited content, platform AI rule and generation mode, generation request, post operation, max count, API publishable, confidence, verified, checked date, legal minimum size, upload guidance key, open verification items.
- **Channel Pack Catalog**: catalog version, defaults, pack groups with versions, packs, CH check definitions, post-fix catalog reference; snapshotted per run.
- **Composed Asset**: id, run, candidate, channel id, file reference, size, bytes, format, content hash, generation mode, versions, layout record, lineage, pre-flight results, safety result, skipped elements, post fixes applied, status.
- **Layout Record**: boxes by role with exact text, font family and pixel size, measured contrast, plate color; logo box and variant; halal mark box; partner mark box; product box.
- **Lineage**: raw generation (with C2PA presence), master, library assets and cutouts, grade recipe, fonts, logo variant, catalog versions, post fixes.
- **Post Fix Operation**: rule id, operation id, parameters, stage (master or channel), catalog version.
- **Channel Check Result**: CH rule id, status, severity, evidence, fix route and target, message key, verified flag, pack version.
- **Listing Pack Export**: run, composed asset ids, content hash, ZIP reference, created time, audit entries for downloads and shares.
- **Partner Brand Asset** (enterprise): partner name, logo asset, product assets, usage permission (grantor, date, evidence reference), within the tenant's library.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of exported files match their pack's exact pixel size, format and file-size cap across the golden set runs (10 UMKM, 10 enterprise).
- **SC-002**: 0 marketplace main, variant, catalog, Google and food delivery files contain added text, logo, price, badge or border (empty overlay log and CH-005, CH-006 pass).
- **SC-003**: 0 food delivery files contain generated pixels, and 100% of Mode A marketplace main images are produced with no image model call.
- **SC-004**: 100% of composed assets that pass the final gate have every required disclaimer verbatim by OCR, legal text at or above the channel minimum size and contrast of at least 4.5:1.
- **SC-005**: 100% of files carry no GPS or camera metadata, and 100% of files containing generated pixels carry the IPTC AI marker readable after download.
- **SC-006**: A full listing pack of up to 8 channels is composed in under 20 seconds after the final image (p95), and each additional re-compose of affected assets finishes in under 10 seconds.
- **SC-007**: A seller can go from the approved result to the WhatsApp share sheet in at most 2 taps, and to a downloaded ZIP in at most 2 taps, on a mid-range Android phone on 4G.
- **SC-008**: At least 90% of `post` findings in the calibration set are resolved by one Composer pass without consuming a loop.
- **SC-009**: 0 cross-tenant reads of composed assets, ZIPs, read links, partner brand assets or validation results in the negative test suite.
- **SC-010**: Changing a pack value reaches new runs through a catalog edit and deploy alone, and 100% of composed assets record the catalog version they used.

## Assumptions

- The 006 seed ids and fields stay canonical; new channel ids follow the same pattern (lowercase, underscores). Tokopedia and TikTok Shop keep separate selectable ids with shared values because the platforms share one seller center.
- The catalog stays a bundled, versioned YAML file in the api configuration as seeded by 006 (data, not code); it is not stored in the 008 rules pack container. A deploy of a data-only change is acceptable for the hackathon.
- UMKM legal and label text minimum size defaults to 20 px at 1080 px width (scaled per canvas), headline minimum 44 px, based on the brand book channel minimums; enterprise brands use their brand book values.
- The halal mark minimum size is 64 px on the shorter side for digital formats until BPJPH guidance is confirmed; the official file is the 008 platform asset.
- Grain seed determinism uses run and channel ids; grain strength comes from the preset recipe.
- Captions shown in the listing pack come from the 006 copy pack; the Composer does not write copy.
- The Web Share API with files is available on current Android Chrome and iOS Safari; desktop browsers use the fallback.
- Share and download analytics beyond audit entries (for example whether the seller actually posted) are not collected.
- Contrast is computed with the WCAG 2.x relative luminance formula over the worst 5th percentile of background pixels in each box.
- Carousel export uses one ratio for all cards; video, animated GIF and banner ads (MPU, leaderboard, billboard) are out of scope for this feature.

## Out of Scope

- The approval gate, approval UI and audit export (010); this feature only reads the approval status.
- The MCP server and tool registration (011); this feature freezes the `validate_channel_spec` service contract that 011 exposes.
- Publishing directly to marketplaces, Meta or WhatsApp through their APIs; WhatsApp Business API, ACS WhatsApp and partner CPaaS.
- Re-signing composed files with a C2PA certificate (pilot).
- Print and out-of-home formats (billboard, baliho), display ads (MPU, leaderboard), video and animated outputs.
- Series look across SKUs, auto catalog, bundles of several products.
- Editing channel packs from the UI (operators edit the catalog file).
- Rubric editor and enterprise brand book ingestion (012).

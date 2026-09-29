# Data Model: Composer and Channel Export (009)

All Cosmos documents live in database `jr` with hierarchical partition keys starting at `/tenantId` (constitution II). Blob paths go through the 001 helper `blob_paths.resolve(ctx, purpose, relative)` (UMKM `<purpose>/<tenantId>/<relative>`, enterprise `ent-<tenantId>/<purpose>/<relative>`). No tenant id is ever returned to clients.

## 1. Channel pack catalog (`services/api/config/channel_packs.yaml`)

Extends the 006 seed (R16) additively. Schema: [contracts/channel-pack-catalog.v1.schema.json](contracts/channel-pack-catalog.v1.schema.json); values: [contracts/channel-pack-catalog.md](contracts/channel-pack-catalog.md).

| Field | Type | Notes |
|---|---|---|
| `catalogVersion` | int | Bumped on any change; snapshotted per run |
| `checked` | date | Research date of the values (2026-09-29) |
| `defaults` | object | `colorSpace: sRGB`, `exportFormat: jpeg`, `exportTargetKb: 1900`, `jpegQualitySearch: [90, 60]`, `maxUpscale: 1.25`, `keepMetadata: [iptc_digital_source_type, lineage_ref]`, `stripMetadata: [gps, camera_exif, owner_name, thumbnail]`, `prohibitedEverywhere: [...]`, `legalMinPxAt1080: 20`, `headlineMinPxAt1080: 44` |
| `groups[]` | array | `{groupId "channel/<name>", version int, channelIds[]}`; every pack in exactly one group |
| `packs[]` | array | see below |
| `checks[]` | array | CH-001 to CH-027 definitions (section 2) |
| `openItems[]` | array | doc 09 open questions `{id 1..12, what, where, channelIds[], status open|confirmed}` |

Pack fields. Seed fields from 006 (unchanged names and values): `channelId`, `tiers[]`, `labelKey`, `ratio`, `genRequest [w, h] | null`, `safeZone {top, bottom, left, right}`, `generationMode generate|cutout_on_white|real_photo_only`, `version`. Added by 009:

| Field | Type | Rule |
|---|---|---|
| `specRef` | string | doc 09 id (for example `tts.main`) or `brandbook.<format>` |
| `group` | string | `channel/*` group id |
| `platform`, `placement` | string | doc 09 values |
| `width`, `height` | int | exact output size |
| `minWidth` | int or null | CH-002 |
| `maxFileKb` | int or null | null means no platform cap (export target still applies) |
| `maxMegapixels` | number or null | Google 64 |
| `formats[]` | enum `jpg, png, webp, gif, bmp, tiff` | first listed that the Composer supports is used, JPEG by default |
| `backgroundRule` | enum `any, white_or_plain_neutral, pure_white_ffffff, match_main, any_non_distracting, clean_uncluttered, simple_plain` | CH-007 |
| `productFillPct` | `[min, max]` or null | CH-008 |
| `overlaysAllowed` | bool | false: Composer skips all overlays |
| `textMaxAreaPct` | number 0..100 | CH-014; 0 when overlays are not allowed |
| `prohibited[]` | string enum | doc 09 tokens |
| `aiGenerationAllowed` | enum `none, packshot_only, full, full_with_disclosure, full_with_metadata` | consistency with `generationMode` (R3) |
| `post` | string | doc 09 post operation note (documentation only) |
| `maxCount` | int or null | CH-025 |
| `apiPublishable` | bool | false for `ig_feed_3x4` (CH-027) |
| `platformCrops[]` | enum `ig_grid_3x4, reel_feed_1x1, meta_catalog_80, story_ui_meta, story_ui_tiktok, story_ui_wa` | CH-016 and preview outlines |
| `legalMinPx`, `headlineMinPx` | int or null | override of defaults (enterprise brand book: 22 feed, 26 story, 18 link and banner) |
| `logoWidthPct` | `[min, max]` or null | enterprise brand book (22 to 30 social) |
| `layoutClass` | enum `square, portrait, story, landscape, banner` | template selection |
| `uploadGuideKey` | string or null | `channels.upload.<channelId>` (i18n) |
| `sources` | string | doc 09 source ids |
| `confidence` | enum `Official, Official-edu, Secondary, UNVERIFIED` | |
| `verified` | bool | true only when confirmed in a logged-in seller account; all false at start except packs whose values come from an official public developer or help page (`ig_feed_4x5`, `ig_feed_1x1`, `ig_feed_191`, `google_product`) |
| `checkedAt` | date | |

## 2. CH check definitions (`checks[]` in the catalog)

`{ruleId "CH-0nn", titleId, titleEn, sellerKey, consoleKey, fixKey, severity BLOCKER|MAJOR|MINOR, severityOverrides [{when, severity}] (for example CH-007 BLOCKER when pure_white_ffffff, CH-018 BLOCKER for google group), method code|vision|code_vision, activation {always | packField + value}, params {...}, fix post|regenerate|input|none, target composer|art_director|user|none, mapsTo[] (MKT-*, AI-01, REG-AI-02), verified bool}`. Thresholds (for example CH-005 text area 0.5%, CH-007 band 5% with mean 250 and std 3 or 12, CH-022 mean L 85 and clipped 2%, CH-020 SSIM 0.95, contact regex, platform lexicon, Google promo lexicon, fake badge lexicon) are `params`. Registered in the 008 rule id registry as owner `009`.

## 3. Composer configuration

- `config/composer.yaml` (`version`): contrast thresholds (`legal 4.5`, `body 4.5`, `largeHeadline 3.0`, `largeHeadlineMinPxAt1080 24`), percentile 5, dilation 4 px; `maxUpscale 1.25`; quality search bounds; halal mark `minShortPx 64`, `widthPct 9`; UMKM logo `widthPct [18, 24]`; clear space default 12% of logo height; busy-background thresholds (Laplacian variance, luminance std); Mode A shadow (opacity 0.35, radius 3%), fill default 80%; grain shadow boost 1.2; composition thread pool 2; Content Safety retry 1.
- `config/composer_layouts.yaml` (`version`, schema `composer-layouts.v1`): templates `{layoutClass, variant standard|bank_footer_strip|cobrand|outlet_card, slots [{role, box [x, y, w, h] fractions of the safe area, align, fontRole headline|body|legal, sizePctOfWidth, maxLines, optional bool, dropPriority}], footerStrip {heightPct [10, 14], colorKey, textColorKey, aiLabelAlign right}, plate {paddingX 1.0, radiusPx [0, 4]}}`.
- `config/post_fix_ops.yaml` (`version`, schema `post-fix-ops.v1`): `ops [{ruleIds[], op, stage master|channel, params}]` per R17.

## 4. `composed_asset` (`jr/runs`, HPK `/tenantId,/id`, id `ca-<ulid>`)

| Field | Type | Notes |
|---|---|---|
| `runId`, `candidateId` | string | 006 ids (`cand-...`) |
| `channelId` | string | catalog id |
| `generationMode` | enum | from the pack |
| `status` | enum `composed, blocked, missing` | `blocked`: an open BLOCKER from pre-flight or final gate; `missing`: no file |
| `missingReason` | enum `cutout_missing, source_too_small, no_compatible_master, source_asset_deleted, compose_failed, cobrand_permission_missing` or null | |
| `file` | object | `{ref (relative blob path), width, height, bytes, format, qualityUsed, contentHash sha256}` |
| `versions` | object | `{catalogVersion, groupId, groupVersion, layoutsVersion, postFixVersion, composerConfigVersion}` |
| `layout` | array | layout boxes (role, box normalized, text, fontFamily, fontPx, contrast, plateColor) as in `composed-asset-input.v1` |
| `logo` | object or null | `{box, variant primary|on_dark|mono_white|mono_black|wordmark, widthPx}` |
| `marks` | array | `{type halal_mark|partner_mark|registration_text|ai_label, box, source, certId?}` |
| `skipped` | array | `{element, reason overlays_not_allowed|no_directive|certificate_expired|text_area_budget|glyphs_missing}` |
| `postFixesApplied`, `postFixesNotApplied` | array of rule ids | |
| `preflight` | array | channel check results (code-decided only) |
| `safety` | object or null | `{worstSeverity 0|2|4|6, categories, analyzedAt}` |
| `metadata` | object | `{digitalSourceType compositeSynthetic|trainedAlgorithmicMedia|none, xmpWritten bool, forbiddenFound []}` |
| `lineage` | object | `{rawGenerationIds[], c2paPresent bool, masterId, libraryAssetIds[], cutoutIds[], gradeRecipeHash, presetId, fonts[], logoVariant, partnerAssetIds[]}` |
| `finalVerdictRef` | string or null | 007 `guardian_verdict` id of the latest final stage |
| `attempt` | int 1..2 | 2 after a re-compose |
| `createdAt`, `updatedAt` | datetime | |

State transitions: (none) > `composed` | `blocked` | `missing`; `composed` or `blocked` > re-compose (attempt 2) > `composed` | `blocked`. A `missing` entry is terminal for the run.

Projection `composed-asset-input.v1` (007) is built from this document plus the copy pack and required disclaimers.

## 5. Run additions (006 run doc and result)

- Run doc `composer` block: `{catalogVersion, groupVersions {groupId: version}, layoutsVersion, postFixVersion, recomposeCount 0..1, channels [{channelId, composedAssetId|null, status}]}`.
- `campaign_result`: `composedAssetIds[]`, `composition done|pending|failed|not_applicable`, `missing[]` with `{channelId, reason}` (006 fields, filled here).

## 6. `listing_pack_export` (`jr/runs`, id `lpx-<runId>`)

`{runId, contentHash (sha256 over sorted composed asset hashes + caption hashes), zipRef, zipBytes, fileNames [], createdAt, lastLinkAt}`; rebuilt only when `contentHash` changes; ZIP blob deleted with the run's assets (010 retention).

## 7. Audit entries (`jr/audit`)

- `composer.asset_composed` per asset: FR-058 fields (references and hashes only).
- `listing_pack.download` / `listing_pack.download_zip` / `listing_pack.share_started`: `{runId, channelIds[], contentHashes[], actor, at}`.
- `library.partner_permission_set`: `{assetId, partnerId, grantedBy, grantedAt, evidenceAssetId?}`.

## 8. Partner brand assets (003 LibraryAsset additive, enterprise only)

`partner {partnerId "pt-<slug>", name (<= 80), role logo|product, permission {grantedBy member id, grantedAt datetime, evidenceAssetId? (library asset in the same tenant)}}`. Brief (006 patch): `enterprise.partnerId` optional; co-brand layout variant only when present and every partner asset used has `permission`.

## 9. Events (additive on the 001 envelope v1)

- `composer.asset_ready`: `{channelId, composedAssetId, status, width, height, bytes, format, reasonCode?}`.
- `composer.completed`: `{composed, missing, blocked, catalogVersion}`.
- `agent.step.phase` values: `compose.plan`, `compose.render`, `compose.encode`, `compose.recompose`.

## 10. Blob layout (purpose `assets`)

`runs/<runId>/composed/<channelId>.<ext>` (attempt 2 overwrites with a new content hash; the audit keeps both hashes), `runs/<runId>/composed/masters/<masterId>-fix<n>.png`, `runs/<runId>/exports/listing-pack-<hash8>.zip`. Reads: `raw-generations`, `cutouts`, `library`, `brandkits` (logo variants, fonts are in the image), platform halal mark `assets/platform/marks/halal-bpjph.png`.

## 11. Validation rules (from spec)

- Exact size (FR-013), upscale at most 1.25x (FR-010), overlays skipped on overlay-free packs (FR-011, FR-025), effective safe zone per side max(pack, brand) (FR-020), legal minimum sizes (FR-021), contrast thresholds (FR-023), text budget priorities (FR-024), cap search (FR-031), metadata (FR-032, FR-033, FR-035), halal validity on composition date (FR-028), partner permission (FR-030).
- Ids: `composedAssetId ^ca-[0-9A-Za-z]{10,40}$`; `channelId ^[a-z][a-z0-9_]{2,40}$`; rule ids `^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$` (`CH-005`, `CMP-TXT-01`).

## 12. Composer rule ids owned by 009

| Id | Severity | Meaning | Fix |
|---|---|---|---|
| `CMP-TXT-01` | MAJOR | Headline does not fit at minimum size in 2 lines | rewrite |
| `CMP-TXT-02` | BLOCKER | Required legal text cannot fit inside the safe zone at minimum size | input |
| `CMP-TXT-03` | MINOR | Glyphs missing in brand and legal fonts | none |
| `CMP-CON-01` | BLOCKER for legal, MAJOR otherwise | Contrast below threshold after remediation | post |
| `CMP-LOGO-01` | MAJOR | Logo source below brand minimum size for the format | input |
| `CMP-HAL-01` | INFO | Halal mark skipped: certificate not valid on composition date | none |
| `CMP-FIX-01` | INFO | Post fix rule id has no operation | none |
| `CMP-META-01` | BLOCKER | Metadata write or read-back failed | post |

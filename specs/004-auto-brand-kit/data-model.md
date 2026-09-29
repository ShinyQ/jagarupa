# Data Model: Auto Brand Kit

Extends the 001 and 003 data models. Cosmos database `jr`, container `brands` (hierarchical partition key `/tenantId`, `/id`, created by 002). Timestamps ISO 8601 UTC, ids ULID-based. Frozen shapes: [contracts/brand-kit-version.v1.schema.json](contracts/brand-kit-version.v1.schema.json), [contracts/rubric.v1.schema.json](contracts/rubric.v1.schema.json), [contracts/resolved-brand.v1.schema.json](contracts/resolved-brand.v1.schema.json). Decisions: [research.md](research.md).

## Brand (`brands`, `type: "brand"`, `id: "b-<ulid>"`)

| Field | Type | Rules |
|---|---|---|
| `id`, `tenantId` | string | one brand per UMKM tenant in this feature; `tenantId` from `TenantContext` only, never returned to the browser |
| `name` | string | 1 to 80 chars; defaults to tenant display name |
| `tier` | enum `umkm`, `enterprise` | copied from tenant at creation |
| `source` | enum `auto_brand_kit`, `brand_book_pdf` | this feature writes `auto_brand_kit` only |
| `status` | enum `none`, `draft_only`, `active` | derived: `active` iff `activeVersion != null` |
| `activeVersion` | int or null | points to a `brand_kit_version` |
| `latestVersion` | int | 0 before the first confirm; monotonic |
| `draftId` | string or null | at most one open draft |
| `activeKitRunId` | string or null | set on admission, cleared on terminal event (1 active kit run) |
| `kitRunsWindow` | `{at: datetime}[]` | admissions in the last 24 h (cap check, trimmed on write) |
| `autoStart` | enum `pending`, `done`, `skipped` | R17 |
| `regulatedRevision` | int | mirror of `brand_regulated.revision` for quick reads |
| `createdAt`, `updatedAt`, `_etag` | | writes use `If-Match` |

State: `none -> draft_only` (first kit run succeeded) `-> active` (first confirm). `active` stays `active` through drafts, confirms and rollbacks. Brand documents are never deleted in this feature.

## Brand Kit Version (`brands`, `type: "brand_kit_version"`, `id: "bkv-<brandId>-<n>"`)

Immutable after create. Shape: [brand-kit-version.v1](contracts/brand-kit-version.v1.schema.json).

| Field | Type | Rules |
|---|---|---|
| `schemaVersion` | const 1 | |
| `brandId`, `version` | string, int >= 1 | `version == n` in the id |
| `tier`, `source` | enums | as Brand |
| `profile` | Profile | below |
| `rubric` | Rubric | [rubric.v1](contracts/rubric.v1.schema.json), section 12 shape |
| `rulesPacks` | RulesPackRef[] | 1 to 30 |
| `origin` | object | `{kind: generated|edited|rollback, sourceRunId|null, sourceDraftId|null, basedOnVersion|null, rollbackOf|null}` |
| `confirmedBy`, `confirmedAt` | string, datetime | userId |
| `files` | object | `{brandbookId, brandbookEn, logo: {primary, onDark, monoWhite, monoBlack, wordmark|null}, previews: {presetId: blob}}` each `{container, blob}` |
| `meta` | object | `{templateId, templateVersion, catalogVersions {fonts, presets, registers, contextPack, categoryPacks, ruleIds}, paletteAlgo, models {photoAnalyst, synthesizer: {deployment, model, effort, fallbackUsed}}}` |

### Profile

| Field | Type | Rules |
|---|---|---|
| `name`, `tagline {id, en}` | string, object | tagline max 60 chars |
| `category` | enum | `makanan_olahan`, `minuman`, `katering`, `kosmetik`, `fashion_batik`, `kerajinan`, `rumah_tangga`, `lainnya` |
| `targetBuyer {id, en}`, `toneWords[]` | | up to 3 tone words |
| `channels[]` | enum | `shopee`, `tokopedia_tiktokshop`, `instagram`, `whatsapp`, `facebook`, `food_delivery` |
| `halalAnswer` | enum | `sudah_halal`, `sedang_proses`, `belum`, `tidak_perlu`, `unknown` (answer only; facts live in `brand_regulated`) |
| `registrationAnswer` | enum | `pirt`, `bpom`, `none`, `unknown` |
| `logo` | object | `{source upload|wordmark, assetId|null, quality {status ok|needs_retake, tipIds[], shortEdgePx, foregroundRatio}, lettering geometric_sans|humanist_sans|rounded|serif|script|handwritten|none}` |
| `palette` | object | `{colors: [{key, role primary|secondary|accent|neutral, hex ^#[0-9A-F]{6}$, nameId, nameEn, provenance extracted|derived|seller, areaShare}], candidates: [{index, hex, areaShare, from logo|product|both}] (<= 8), approvedPairs: [{text key, background key, ratio >= 4.5}]}`; 5 to 8 colors; 1 or 2 primary; exactly 2 neutrals derived unless seller replaced |
| `typography` | object | `{headline {family, weight}, body {family, weight}, legal {family, weight}, alternates: [{headline, body, legal}] (2)}`; families in the whitelist enum |
| `tone` | object | `{principles [{id, en}] (3), register santai_umkm|formal_bank|gaul_muda, sapaan kak|kamu|Anda, emojiMax 0..3, exclamationMax 1, captionMaxWords 60, samples [{id, en}] (3), voiceSamples string[] (0..10), reviewFlag bool}` |
| `photography` | object | `{lighting, backgrounds[], props[], angle, grade, sceneLibrary [{id, en}] (5)}` (Bahasa text with EN rendering) |
| `stylePresets` | array | 4 to 6 `{presetId, default bool, lut LutRecipe}`; exactly one default; includes `hp_jujur` |
| `do`, `dont` | `{id, en}[]` | exactly 5 each |
| `products` | array | `{skuClusterId, coverAssetId, name}`; references only (library is the source of pixels and cutouts) |
| `bannedTerms` | object | `{custom: string[] (0..50)}`; merged lists live in the rubric |

LutRecipe: `{base warm_natural|neutral_muted|warm_lifted|minimal|brand_paper, temperatureK -800..800, tint -20..20, saturation 0.7..1.1, contrast 0.85..1.15, blackLift 0..0.08, grainSigma 0..4, vignettePct 0..15, sharpenPercent 0..80, paperColorKey|null}`.

RulesPackRef: `{packId ^[a-z]+/[a-z0-9-]+$, version int >= 1, scope global|tier|category|channel|brand, reason string, resolved bool}` (resolved is always false until 008).

## Brand Kit Draft (`brands`, `type: "brand_kit_draft"`, `id: "bkd-<ulid>"`)

| Field | Type | Rules |
|---|---|---|
| `brandId` | string | |
| `profile`, `rubric`, `rulesPacks` | as version | always re-derived rubric (R7) after edits |
| `fontPairings` | array (3) | selectable options; `typography` equals one of them |
| `sectionState` | map section to `{provenance generated|seller|kept_from_active, changedFromActive bool, warnings[]}` | sections: `logo`, `palette`, `typography`, `tone`, `photography`, `presets`, `do_dont`, `rubric` |
| `warnings` | `{code, section, params}[]` | codes from R6 |
| `runId` | string or null | null for drafts created by editing or rollback preview |
| `basedOnVersion` | int or null | active version when the draft was created |
| `files` | object | draft logo variants and previews under `drafts/<draftId>/` |
| `createdBy`, `createdAt`, `updatedAt`, `_etag` | | edits require `If-Match` |

Lifecycle: created by a successful kit run (replacing an unconfirmed draft only after the seller confirmed replacement at start), or by "Ubah" on the active version (copy); ends by confirm (deleted after the version exists) or discard.

## Brand Regulated (`brands`, `type: "brand_regulated"`, `id: "reg-<brandId>"`)

| Field | Type | Rules |
|---|---|---|
| `revision` | int | +1 per save |
| `halalCertificates` | array (0..20) | `{certId "hc-<ulid>", number, issuer BPJPH|MUI_legacy, issuedAt date|null, expiresAt date, skuClusterIds[] (>= 1), photoAssetId|null, verified false}` |
| `registrations` | array (0..100) | `{skuClusterId, type PIRT|BPOM_MD|BPOM_ML|BPOM_NA, number (normalized), verified false}`; one per (sku, type) |
| `attestedBy`, `attestedAt` | | required on every save |
| `_etag` | | `If-Match` |

Derived at read time per product: `halal: {status valid|expiring|expired|none, certId|null, expiresAt|null}`, `registrations[]`. `expiring` = valid and expiry within 30 days.

## Kit Run (001 `runs`, `kind: "brand_kit"`)

`input = {logoAssetId|null, noLogo bool, productAssetIds[3..10], answers {category?, targetBuyer? (<= 120 chars), toneWords? (<= 3 x 24 chars), halal?, registration?, channels?[]}, businessName? (<= 80), replaceDraft bool, reason manual|autostart|seed}`; credits estimated 0, settled 0; `usage = {photoAnalystCalls, synthesizerCalls, fallbackCalls, inputTokens, outputTokens, reasoningTokens, segmentations}`; terminal `result = {brandId, draftId}`; failure codes `BRANDKIT_INPUT_INELIGIBLE`, `BRANDKIT_SYNTHESIS_FAILED`, `BRANDKIT_VALIDATION_FAILED`, `SYSTEM_RESTART`.

## Resolved Brand (not stored; [resolved-brand.v1](contracts/resolved-brand.v1.schema.json))

`{schemaVersion 1, brandId, kitVersion, tier, source, profile, rubric, rules_packs, regulated {revision, products [{skuClusterId, halal {...}, registrations []}]}, warnings []}`. The field name `rules_packs` matches the constitution and doc 19 wording.

## Run event addition

`brandkit.section_ready` (see [contracts/run-event.brandkit.patch.json](contracts/run-event.brandkit.patch.json)); steps via `run.progress` (`brandkit.prepare`, `brandkit.logo`, `brandkit.palette`, `brandkit.photos`, `brandkit.synthesize`, `brandkit.validate`, `brandkit.render`); `run.succeeded.data.result = {brandId, draftId}`; `library_ingest` terminal result may carry `followUpRunId` (R17).

## Configuration data

- `services/api/config/tiers.yaml` additions: `runKindPrices.brand_kit: 0`; per tier `brandKit: {autoEnabled (umkm true, enterprise false), maxActiveRuns 1, maxRunsPer24h (umkm 5, enterprise 10), minProducts 3, maxProducts 10}`.
- `services/api/config/brand/`: `fonts.yaml`, `style_presets.yaml`, `registers.yaml`, `context_pack.id.yaml`, `category_packs.yaml`, `channel_packs_refs.yaml`, `rubric_templates/umkm-default.v1.yaml`, `rule_ids.yaml`, `banned_phrases.yaml` (doc 20 EN and ID lists), `regulated.yaml`, `tips.yaml`.

## Blob layout (`brandkits`)

`<tenantId>/brandkits/<brandId>/drafts/<draftId>/{logo_primary.png, logo_on_dark.png, logo_mono_white.png, logo_mono_black.png, wordmark.png, swatches.png, preview_<presetId>.jpg}` and `<tenantId>/brandkits/<brandId>/v<n>/{same files, brandbook.id.md, brandbook.en.md}`. Read links per blob, 15 minutes, after tenant check.

## Audit entries (001 shape)

`brand.kit_confirmed`, `brand.kit_rolled_back`, `brand.draft_discarded`, `brand.regulated_updated`, `brand.autostart_triggered`; `target` = brand id plus version or regulated revision; `before`/`after` limited to changed fields (regulated numbers included, this is the tenant's own business data).

## Relationships

- Tenant 1..1 Brand (UMKM, this feature); Brand 1..n Brand Kit Version; Brand 0..1 Brand Kit Draft; Brand 1..1 Brand Regulated.
- Profile products n..1 SkuCluster (003); logo 0..1 LibraryAsset (003); halal certificate n..n SkuCluster; registration n..1 SkuCluster; certificate photo 0..1 LibraryAsset.
- Kit Run 0..1 Draft; Version 0..1 source run.
- Later: runs of 006 pin `{brandId, kitVersion, regulatedRevision}`; 008 resolves `rules_packs`; 012 writes Brand and Version documents with `source: brand_book_pdf` in the same container and schema.

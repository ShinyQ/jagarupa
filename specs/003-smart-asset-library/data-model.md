# Data Model: Smart Asset Library

Extends the 001 data model. Cosmos database `jr`, container `assets` (hierarchical partition key `/tenantId`, `/id`, created by 002). Timestamps ISO 8601 UTC, ids ULID-based. Frozen shape: [contracts/library-asset.v1.schema.json](contracts/library-asset.v1.schema.json). Decisions: [research.md](research.md).

## LibraryAsset (`assets`, `type: "library_asset"`, `id: "la-<ulid>"`)

| Field | Type | Rules |
|---|---|---|
| `schemaVersion` | const 1 | additive changes only within 1 |
| `id`, `tenantId` | string | `tenantId` from `TenantContext` only; never returned to the browser |
| `brandId` | string or null | reserved for 004 (link to the tenant brand); null in this feature |
| `status` | enum | see state machine below |
| `slot` | enum `photo`, `logo` | from the upload form |
| `category` | enum (12) | `product`, `packaging`, `logo`, `store_front`, `store_interior`, `staff`, `owner`, `prop`, `background`, `lifestyle`, `menu`, `other` (`campaign_visual` removed by descope 2026-09-30) |
| `categoryConfidence` | number 0..1 | from verbalization |
| `skuClusterId` | string or null | `sku-<ulid>`; only for `product`, `packaging` (null otherwise) |
| `productName`, `variant` | string or null | max 80 chars each |
| `description` | object | `{captionId, captionEn, scene, props[], tags[], hasText, ocrText}`; redacted (R6) |
| `dominantColors` | `{hex, ratio}[]` | 1 to 5, code-computed (R4) |
| `quality` | object | `{score 0..100, band good|fair|poor, blur, exposure, resolution, framing (each 0..100), retakeTipIds[]}` |
| `fingerprint` | object | `{sha256, phash (16 hex), width, height}` |
| `duplicate` | object | `{groupId|null, isPrimary bool, primaryId|null, notDuplicateOf[]}` |
| `people` | object | `{count int, consent not_applicable|unknown|granted|declined, consentBy|null, consentAt|null}` |
| `cutout` | object | `{status none|ready|needs_review|failed, reasons[], foregroundRatio, bbox [x,y,w,h] 0..1, file|null, segmenter}` |
| `safety` | object | `{status pending|pass|needs_review|quarantined, maxSeverity 0..7, categories[], confirmedBy|null}` |
| `files` | object | `{original, working, thumb}` each `{container, blob, mime, bytes, width, height}`; `cutout` file under `cutout.file` |
| `embeddings` | object | `{image ok|pending|failed|none, imageModel, text ok|failed|none, textModel}`; vectors live only in the index |
| `lineage` | object | `{batchId, runIds[], uploadedBy, source upload|retake|seed, retakeOf|null, fileName, uploadedAt}` |
| `userEdited` | string[] | subset of `category`, `productName`, `variant`, `tags`, `skuClusterId`; automatic processing never overwrites these |
| `models` | object | `{verbalizer {deployment, model, effort}, embed, vision {apiVersion, modelVersion}, safety, segmenter}` for audit |
| `indexState` | enum `none`, `current`, `stale` | reconcile marker |
| `purgeState` | enum `none`, `pending`, `done` | delete marker |
| `failure` | object or null | `{code, step, at}` |
| `createdAt`, `updatedAt`, `processedAt`, `deletedAt`, `deletedBy` | | |

State machine (`status`):

```
uploaded -> processing -> ready | needs_review | duplicate | quarantined | failed
failed -> processing (reingest)
ready | needs_review -> processing (reingest after recategorization)
needs_review -> ready (user confirms safety review, or cutout reason cleared)
duplicate -> ready (not-duplicate override or primary deleted: next best becomes primary)
any non-deleted -> deleted (tombstone; files purged; index entry removed)
uploaded (batch never committed, 60 min) -> removed (record deleted, no tombstone)
```

`needs_review` covers safety severity 2 until confirmed; a cutout `needs_review` alone does NOT change `status` (asset stays `ready`, cutout flagged). Tombstone keeps only `id`, `tenantId`, `type`, `status`, `category`, `fingerprint.sha256`, `deletedAt`, `deletedBy`, `lineage.batchId`.

Validation: at least one of `productName` or `description.captionId` non-empty when `ready`; `skuClusterId` non-null only for product and packaging; `people.consent` is `not_applicable` iff `count == 0` and category not `staff`/`owner`; `duplicate.isPrimary == false` implies `status == duplicate`.

Composition-eligible (FR-042): `status == ready` and `duplicate.isPrimary` and `safety.status == pass` and `people.consent in (not_applicable, granted)`.

## SkuCluster (`assets`, `type: "sku_cluster"`, `id: "sku-<ulid>"`)

| Field | Type | Rules |
|---|---|---|
| `tenantId`, `id` | | |
| `name` | string | 1 to 80 chars |
| `variants` | string[] | distinct variants of members |
| `coverAssetId` | string or null | member with highest quality unless user-set |
| `memberCount` | int | maintained on membership change |
| `source` | enum `ai`, `user` | `user` after rename, merge target choice, or split |
| `userEdited` | string[] | `name`, `coverAssetId` |
| `mergedInto` | string or null | set on merge; merged clusters are deleted after members move |
| `createdAt`, `updatedAt` | | |

Membership lives on `LibraryAsset.skuClusterId` (single source); a cluster with 0 members is deleted.

## Ingest batch (`assets`, `type: "library_batch"`, `id: "lb-<ulid>"`)

`{tenantId, createdBy, state open|committed|expired, items [{assetId, clientId, fileName, declaredSha256, declaredBytes, received bool}], runId|null, expiresAt, createdAt}`. Committed batches are kept 7 days for troubleshooting, then deleted by the reconciler.

## Ingest run (001 `runs`, `kind: "library_ingest"`)

`input = {batchId, assetIds[1..30], reason upload|reingest|seed}`; credits estimated 0, settled 0; `usage = {verbalizerCalls, fallbackCalls, inputTokens, outputTokens, reasoningTokens, embedCalls, visionCalls, safetyCalls, segmentations}`; terminal `reason`: `all_processed` or `partial`.

## Run event addition

`library.asset_processed` (see [contracts/run-event.library.patch.json](contracts/run-event.library.patch.json)); batch steps via `run.progress` (`step`: `library.normalize`, `library.assets`, `library.cluster`, `library.index`).

## Library search document (`assets-idx`, `kind: "library"`)

Fields: [contracts/assets-idx.library-fields.json](contracts/assets-idx.library-fields.json). Key = asset id. Only primary, non-deleted, non-quarantined assets are indexed; duplicates are removed from the index while hidden. No pixels, storage paths, links, uploader or personal data.

## Configuration data

- 001 pricing config (`config/platform.yaml`) addition: `runKindPrices.library_ingest: 0`. Library caps (one set, no tier) in `services/api/config/library.yaml` `caps: {maxBatchFiles: 30, maxFileBytes: 10485760, maxActiveAssets: 300, maxIngestPer30Days: 150}`.
- `services/api/config/library.yaml` (also): category list and labels keys, quality weights (`blur 0.35, exposure 0.25, resolution 0.15, framing 0.25`) and band limits (70, 50), sub-score thresholds per tip, retake tip catalog, duplicate thresholds (`phashMax 6`, `imageCosMin 0.95`, `phashOnlyMax 4`), cluster thresholds (`imageCosJoin 0.80`, `nameSimMin 0.6`, `imageCosAlone 0.88`), cutout checks (`fgMin 0.05`, `fgMax 0.90`, `dominantComponentMin 0.85`, `holesMax 0.02`), concurrency values, segmenter model.
- Retake tip catalog: [contracts/retake-tips.md](contracts/retake-tips.md).

## Audit entries (001 shape)

Actions: `library.asset_deleted`, `library.consent_changed`, `library.asset_quarantined`, `library.safety_confirmed`, `library.sku_merged`, `library.sku_split`, `library.duplicate_overridden`; `target` = asset or cluster id; `before`/`after` limited to changed fields.

## Relationships

- LibraryAsset n..1 SkuCluster (product, packaging only).
- LibraryAsset n..1 duplicate group (primary is a LibraryAsset).
- LibraryAsset n..1 Ingest batch, n..n runs (`lineage.runIds`).
- LibraryAsset 0..1 retake source (`lineage.retakeOf`).
- Later: FinalAsset (006) references LibraryAsset ids used; BrandKit (004) reads logo, product assets and dominant colors; MCP `find_similar_assets` (011) calls the similarity service function.

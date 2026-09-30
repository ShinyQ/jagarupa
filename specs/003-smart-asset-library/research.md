# Research: Smart Asset Library

Decisions for [plan.md](plan.md). Sources: docs 08 (2.1), 14, 19, 20, 21, 00-conventions, specs 001 and 002, constitution v1.0.0. Items marked **UNVERIFIED** are checked in the day-0 spike tasks.

## R1. Upload path: declared batch, per-file PUT through a BFF Route Handler

- **Decision**: Three calls. (1) Server Action `createLibraryBatch` -> api `POST /api/v1/library/batches` with `{files: [{clientId, fileName, mime, bytes, sha256, slot}]}`; the api checks role, demo allowlist, batch size, per-file size and library caps, resolves content-hash matches against the tenant (FR-020), creates `uploaded` asset records and returns `{batchId, items: [{clientId, assetId | existingAssetId, action: "upload" | "exists" | "rejected", reason?}]}`. (2) Per file, the browser `PUT`s bytes with `XMLHttpRequest` (progress events) to the BFF Route Handler `app/api/v1/library/batches/[batchId]/files/[assetId]/route.ts`, which streams the body with `proxyToBackend(..., {requestMode: "stream"})` to api `PUT /api/v1/library/batches/{batchId}/files/{assetId}`. (3) Server Action `commitLibraryBatch` -> api `POST /api/v1/library/batches/{batchId}/commit` returns `202 {runId}` and starts run kind `library_ingest`.
- **Rationale**: Constitution I forbids browser-to-Blob and 002 CORS allows only `GET, HEAD`; a URL is required for streamed bodies with progress, so a Route Handler is the sanctioned exception (AGENTS data access convention). Server Actions have a small default body limit and no upload progress. Declaring first lets the api refuse over-cap batches and skip identical files before any bytes move (FR-003, FR-020).
- **Alternatives**: direct upload with a write SAS (violates I, needs CORS PUT); single multipart request (no per-file retry, all-or-nothing on 4G); Server Action with raised body limit (no progress, memory buffering).
- Server re-hashes received bytes; a mismatch with the declared hash rejects that file (`HASH_MISMATCH`). Uncommitted batches expire after 60 minutes; the reconcile loop deletes their records and blobs. Commit with missing files marks those assets `failed` with reason `upload_incomplete`.

## R2. Client-side downscale

- **Decision**: `lib/library/downscale.ts` uses `createImageBitmap(file, {imageOrientation: "from-image"})` and `OffscreenCanvas` (fallback `<canvas>`) to 2048 px long edge, JPEG quality 0.88 (PNG if the source has alpha), then `crypto.subtle.digest("SHA-256")` of the bytes to send. Decode failure (HEIC on Chrome/Android) sends the original if at most 10 MB, else rejects with `FILE_TOO_LARGE`. Canvas re-encode drops EXIF, including GPS.
- **Rationale**: doc 19 4.1 (save 4G data); predictable server load; hash of sent bytes enables pre-transfer dedupe.
- **Alternatives**: WASM HEIC decoder in the browser (bundle size over the 200 KB budget).

## R3. Ingest orchestration inside the 001 run lifecycle

- **Decision**: New run kind `library_ingest` in `services/api/app/runs/kinds/library_ingest.py`, price 0 in the 001 pricing config `config/platform.yaml` (`runKindPrices.library_ingest: 0`), input `{batchId, assetIds[1..30], reason: "upload" | "reingest" | "seed"}`. The kind builds a new Microsoft Agent Framework graph workflow per run (constitution platform constraint, same fan-out/fan-in pattern as doc 19 1.2): executor `prepare` (load batch) fans out to one `asset_pipeline` executor invocation per asset (steps: normalize, safety, fingerprint and metrics, verbalize, embed image, embed text, segment, finalize quality, dedupe), fan-in to `cluster`, then `index`, then `finalize`. Concurrency is bounded inside the executors: per run `LIBRARY_ASSET_CONCURRENCY=4`, a process-wide semaphore for model calls `LIBRARY_MODEL_CONCURRENCY=6`, and a single-thread executor for segmentation `LIBRARY_SEGMENTER_WORKERS=1` (1 vCPU). Workflow events are mapped to run events by the 001 run service. Per-asset failures do not fail the run; the terminal event carries `reason: "partial"` when any asset failed. Model calls are plain structured calls (no agent tool loop).
- **Rationale**: reuses admission, fair queue, events, credits settle (0), restart recovery from 001; bounded concurrency meets SC-001 without exceeding `chat` TPM (200K) or Vision limits.
- **Alternatives**: Container Apps job per batch (cold start, more infra); plain asyncio pipeline (simpler, but deviates from the constitution's one-workflow-per-run platform rule and loses workflow telemetry).

## R4. Normalization and code metrics

- **Decision**: Pillow + `pillow-heif` for HEIC/HEIF, `ImageOps.exif_transpose`, strip all EXIF except orientation-free ICC profile, convert to sRGB, working copy max 2048 px JPEG q90 (PNG if alpha), thumbnail 512 px WebP q80. Originals are re-saved without GPS/serial EXIF tags (pixels untouched, `piexif` removal) before storage. Metrics in numpy: blur = variance of Laplacian on 1024 px grayscale; exposure = share of pixels under 5% and over 95% luminance plus mean luminance; resolution from the short side; dominant colors = k-means (k=5, 10 iterations, seeded) in CIELAB on a 128 px copy (masked by the cutout alpha when present), merged when delta E under 8. Perceptual hash `imagehash.phash` 64-bit.
- **Rationale**: deterministic, cheap, same values reused by 004 (palette) and fidelity checks later (constitution V, IV).
- **Alternatives**: OpenCV (large wheel, not needed); model-estimated quality only (non-deterministic, costlier).

## R5. Safety screen

- **Decision**: Azure AI Content Safety image analysis (`AZURE_CONTENT_SAFETY_ENDPOINT`, East US 2, managed identity) on the working copy before any model call; max severity 0 pass, 2 `needs_review`, 4 or above `quarantined` (constitution V thresholds). Failure of the safety call retries 3 times, then the asset fails closed (`failed`, reason `safety_unavailable`).
- **Rationale**: G4 image input screening per doc 13 and constitution XI; fail closed.

## R6. Verbalization and categorization

- **Decision**: One Responses/Chat Completions call per asset on deployment `chat` (`gpt-6-luna`, `reasoning_effort=xhigh`, `CHAT_REASONING_EFFORT`), fallback `chat-fallback` (`gpt-6-sol`, `high`) on 429/5xx/timeout after 2 retries. Input: the working copy downscaled to 1536 px long edge (JPEG q85) plus the slot hint (`logo`) and the category list. Output: strict JSON schema [contracts/verbalization.v1.schema.json](contracts/verbalization.v1.schema.json) (flat; `category`, `categoryConfidence`, `productNameGuess`, `variant`, `scene`, `props[]`, `peopleCount`, `hasText`, `ocrText`, `captionId`, `captionEn`, `tags[]`, `framing {score, issues[]}`, `retakeTipIds[]`). Prompt forbids naming or describing identity of people and copying phone numbers or addresses; a code post-filter redacts phone-number and email patterns from `ocrText`, captions and tags before storage and indexing. `user` parameter `"<tenantId>:<runId>"`.
- **Rationale**: 08 section 2.1 schema; constitution IX (Luna xhigh, Sol high ceiling); doc 21 F1 (1536 px).
- **Alternatives**: Vision Read OCR for text (extra call; the GPT read is enough for tags; Read stays for the Slop Detector later).

## R7. Image and text embeddings

- **Decision**: Image vector: Azure Vision multimodal embeddings 4.0 `POST {AZURE_VISION_ENDPOINT}/computervision/retrieval:vectorizeImage?api-version=2024-02-01&model-version=2023-04-15` with an Entra token (`Cognitive Services User` on `ai-jr-eus-*`, granted by 002), 1024 dims. Text vector: `embed` (`text-embedding-3-large`, 3072 dims) over `productName | variant | captionId | captionEn | tags | category label`. Image vector failure: store asset without it, set `embeddings.image = "pending"`, reconcile loop retries every 10 minutes up to 6 times.
- **Rationale**: user-specified Vision 4.0; East US placement (doc 21); 002 index dims 3072/1024. Image Analysis 4.0 retires 2028-09-25 (doc 14): acceptable for hackathon; model version recorded on each asset for a later migration (Cohere Embed v4).
- **Alternatives**: Cohere Embed v4 (UNVERIFIED availability); verbalization-only similarity (misses visual similarity).

## R8. Duplicates and product clustering

- **Decision**: Near-duplicate if pHash Hamming distance <= 6 AND image cosine >= 0.95 (either missing: pHash <= 4 alone). Candidates: same-batch assets plus the tenant's existing primaries fetched from the index by image-vector kNN (k=10, tenant filter). Primary = highest `quality.score`, tie earliest `createdAt`. SKU clustering for `product`/`packaging`: candidate clusters = clusters of the top 10 kNN neighbours plus same-batch assets; join a cluster when mean image cosine to its members >= 0.80 and normalized product-name similarity (token set ratio) >= 0.6, or image cosine >= 0.88 alone; otherwise agglomerative grouping inside the batch with the same rules creates new clusters. Cluster name = most frequent `productNameGuess`, variants = distinct `variant` values. User overrides (`notDuplicateOf[]`, user-set `skuClusterId`) are hard constraints. All thresholds in `config/library.yaml`, calibrated on the demo set (task).
- **Rationale**: doc 08 2.1 (pHash + vector threshold), doc 19 fidelity thresholds as starting points; deterministic and explainable.
- **Alternatives**: HDBSCAN over all tenant vectors (heavier, unstable ids when the library grows); model-only grouping (non-deterministic, costly).

## R9. Segmentation

- **Decision**: `rembg` with `onnxruntime` CPU in the api image, model `birefnet-general-lite` by default and `isnet-general-use` as the configured fast fallback (`SEGMENTER_MODEL`); weights downloaded at image build with a pinned sha256 into `U2NET_HOME=/opt/models` (no runtime download). Input working copy at 1024 px long edge, mask upscaled to working size, alpha applied to original working pixels (no pixel regeneration), saved as PNG in `cutouts`. Checks (doc 19 2.4): foreground ratio 5% to 90%, one dominant connected component (>= 85% of foreground), bbox not touching the frame edge on more than one side, interior holes under 2% of bbox; failures give `needs_review` with reason codes. Latency budget 4 s per image at 1 vCPU (**UNVERIFIED**, spike task); if over budget the default switches to `isnet-general-use`.
- **Rationale**: constitution IV (rembg/BiRefNet, original pixels), Azure Vision background removal retired (doc 19).
- **Alternatives**: separate GPU segmenter container (pilot option); model transparency (forbidden by IV).
- **Spike note (2026-09-30, local, one thread, warm)**: `isnet-general-use` about 1.0 s per image, `birefnet-general-lite` about 8.7 s per image on a developer laptop, so BiRefNet cannot meet the 4 s budget on 1 vCPU. `config/library.yaml` therefore defaults to `isnet-general-use` with `birefnet-general-lite` as the configured alternative; the measurement on `ca-jr-api` (T049) remains open and needs `dev`.

## R10. Search index extension and query builder

- **Decision**: 003 owns the `kind: library` field set in [contracts/assets-idx.library-fields.json](contracts/assets-idx.library-fields.json), merged additively into 002's `infra/data/search/assets-idx.json` and applied by a post-provision extension step `infra/hooks/postprovision.d/31_library_index.py` (PUT, additive only; aborts with guidance if a type conflict would require `--recreate-index`). Semantic configuration `sem` is updated to `titleField=productName`, `contentFields=[captionId, captionEn, ocrText]`, `keywordsFields=[tags]`. `tenantId` keeps 002's name. All queries go through `app/library/search/query_builder.py`, whose only constructor takes a `TenantContext` and always emits `tenantId eq '<id>' and kind eq 'library'` (plus `isPrimary eq true and status eq 'ready'` for user search and `consentStatus ne 'unknown' and consentStatus ne 'declined' and safetyStatus eq 'pass'` for composition-eligible queries); tenant ids are validated against `^t-[a-z0-9-]{3,60}$` before interpolation. Hybrid query = `search` text + `VectorizableTextQuery` on `textVector` (002's `embed` vectorizer), `queryType=semantic`, `semanticConfiguration=sem`, top 24. Find similar = raw `VectorizedQuery` on `imageVector` (vector fetched by key lookup with the same tenant check) + `VectorizableTextQuery` on `textVector` using the asset's caption, fused by RRF, excluding the asset and its duplicate group, top 12.
- **Rationale**: doc 14 recommendation (push mode, GA core); constitution II (server-side filter); 002 FR-022/FR-023 (index provisioned by 002, extension point).
- **Alternatives**: separate `library-idx` (conventions name one index); indexer with skillset (debugging cost, preview skills).
- If 002's definition names the vector fields differently, 003 uses 002's names (the contract file maps logical names to 002 names).

## R11. Record store, consistency and reconcile

- **Decision**: Cosmos container `assets` (HPK `/tenantId`, `/id`, from 002) holds `library_asset` and `sku_cluster` documents (and later `final_asset` from 006). Writes use `If-Match` ETags (FR-039). After each record write, the api pushes the index change inline; on failure the record gets `indexState: "stale"`. A `LibraryReconciler` background task in the api (every 60 s) re-pushes `stale` entries, purges files of `deleted` assets with `purgeState: "pending"`, expires uncommitted batches, purges quarantined originals after 30 days and retries pending image vectors. Script `scripts/reindex_library.py --tenant <id> | --all` rebuilds index entries from Cosmos (used after `--recreate-index`).
- **Rationale**: Cosmos is the source of truth (synthesis C11); single api replica makes an in-process loop safe (001 in-memory registry precedent).
- **Alternatives**: Cosmos change feed processor (extra lease container, overkill for one replica).

## R12. Blob layout (001 R6 helper)

- **Decision**: `blob_paths.resolve(ctx, purpose, relative)`: purposes `originals`, `library`, `cutouts`; relative paths `library/<assetId>/original.<ext>`, `library/<assetId>/working.<jpg|png>`, `library/<assetId>/thumb.webp`, `library/<assetId>/cutout.png`. Container `<purpose>`, blob `<tenantId>/library/<assetId>/...` (single layout; the enterprise container layout was removed by the 2026-09-30 descope). Read links: `issue_read_sas` per blob, 15 minutes, only for non-quarantined, non-deleted assets.
- **Rationale**: 001 R6 and constitution II; containers exist from 002.

## R13. Permissions, demo allowlist, audit

- **Decision**: permissions `library.read` and `library.write` = `owner` (the only tenant role; FR-047), added to the 001 permission map. Demo allowlist (`lib/demo/demo.config.ts`) adds: `POST /api/v1/library/batches`, `PUT /api/v1/library/batches/*/files/*`, `POST /api/v1/library/batches/*/commit`, `POST /api/v1/library/assets/*/reingest`, `PATCH /api/v1/library/assets/*`, `PUT /api/v1/library/assets/*/consent`, `POST /api/v1/library/assets/*/duplicate-override`, `POST /api/v1/library/skus*`, `PATCH /api/v1/library/skus/*`; `DELETE` stays refused (FR-048). The api mirrors the demo rule for defense in depth. Audit actions: `library.asset_deleted`, `library.consent_changed`, `library.asset_quarantined`, `library.sku_merged`, `library.sku_split`, `library.duplicate_overridden`.

## R14. Progress event

- **Decision**: Add `library.asset_processed` to run event schema v1 (additive: enum entry, one `if/then` block, one example): `data = {assetId, status (ready|needs_review|duplicate|quarantined|failed), category?, qualityBand?, skuClusterId?, duplicateOf?, reasonCode?, processed, total}`. Batch steps use `run.progress` with steps `library.normalize`, `library.cluster`, `library.index` and `messageKey` `library.progress.*`. No thumbnails or links in events; the client refreshes the grid through a Server Action on each event (debounced 1 s).
- **Rationale**: 001 contract rules (additive within v1, no tenant ids, refs not binaries).

## R15. UI structure

- **Decision**: Seller: `app/(seller)/app/library/page.tsx` (grid with segmented control "Kategori | Produk", filter sheet, search field, FAB "Tambah foto"), `app/(seller)/app/library/upload/page.tsx` (camera, gallery, logo slot, per-file progress, live ingest timeline), `app/(seller)/app/library/[assetId]/page.tsx` (detail, edit sheet, consent card, retake, "Mirip ini"), `app/(seller)/app/library/products/[skuId]/page.tsx` (merge, split, rename, cover). On desktop viewports the same pages widen the grid and the upload panel accepts drag and drop (no separate console; removed by descope). Shared components in `components/library/` built from `components/ui` primitives, `DataTableShell`, `PaginationBar`, `StatCard` for counts; Fluent 2 pure flat; icons from the existing icon set (no sparkle icons, no emoji). Bottom nav entry "Pustaka" (en "Library").
- **Rationale**: 001 seller app and design rules; constitution VII, XII.

## R16. Cost and limits

- **Decision**: Estimated per photo: Luna about 2.5K input + 3.5K output incl. reasoning tokens = about USD 0.002; embeddings about USD 0.0001; Vision vectorize about USD 0.0001; Content Safety image about USD 0.001; total about USD 0.003 (SC-012 target 0.01). Caps in the `caps:` block of `config/library.yaml`, one set with no tier (FR-005). Rolling 30-day counter = count of `library_asset` docs with `createdAt` in window for the tenant (partition-scoped query).

## R17. Seeding

- **Decision**: `services/api/seed/library/<tenantId>/` holds fictional, consented demo images (Bu Sari: about 20 photos incl. logo, duplicates, one blurry shot, one staff photo with consent pre-granted in a sidecar; the only demo tenant) with a `manifest.json` (file, slot, preset consent). `scripts/seed_demo_library.py` creates a batch through the same service layer and runs `library_ingest` with `reason: "seed"`; idempotent via `lineage.source == "seed"` count. Registered as post-provision extension step `infra/hooks/postprovision.d/60_seed_library.py` (after 002 core seeding).

## R18. Testing (minimal, constitution XIII)

- **Decision**: PR (no Azure): OpenAPI snapshot diff incl. library paths; run event schema with the new type and example; `library-asset.v1` and `verbalization.v1` schema examples; flat-schema lint extended to `contracts/library/*.json`; i18n parity for `library.category.*`, `library.tip.*`, `errors.*` new codes; index field contract check (names and types vs `infra/data/search/assets-idx.json`); query builder test (tenant filter always present, injection-safe); cross-tenant API suite with repository, blob and search doubles (001 precedent, fixtures only). Live (`@pytest.mark.live`, main/manual): cross-tenant suite against `dev` including real search queries; Playwright happy path extended with a 3-photo upload (no image engine call, quota-safe).

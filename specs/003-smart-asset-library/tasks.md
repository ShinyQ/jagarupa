---

description: "Task list for 003 smart-asset-library"
---

# Tasks: Smart Asset Library

**Input**: Design documents from `/specs/003-smart-asset-library/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per constitution XIII and II: contract tests for every contract this feature adds or extends (OpenAPI snapshot, run event schema addition, LibraryAsset v1, verbalization v1, index fields, flat-schema lint, i18n parity) and the cross-tenant negative suite run in PR CI without Azure; the same cross-tenant suite runs live against `dev` on main and manually. No mock mode: repository, blob and search doubles exist only as test fixtures. Other tests are deliberately minimal.

**Organization**: Tasks are grouped by user story so each story can be implemented and validated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 to US7 from spec.md (US8 removed by descope 2026-09-30)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies, config and frozen contracts in the repo.

- [X] T001 Add api dependencies with uv in `services/api/pyproject.toml`: `pillow-heif`, `imagehash`, `piexif`, `rembg[cpu]` (with `onnxruntime`), `azure-search-documents>=11.6`, `azure-ai-contentsafety`, `rapidfuzz`; pin `numpy`; run `uv lock`
- [X] T002 [P] Copy frozen contracts into the repo: `contracts/library/library-asset.v1.schema.json`, `contracts/library/verbalization.v1.schema.json`, `contracts/library/examples/library-asset.ready.json` from `specs/003-smart-asset-library/contracts/`
- [X] T003 [P] Apply `contracts/run-event.library.patch.json` to `contracts/events/run-event.v1.schema.json` (enum entry, one if/then block, `$defs.libraryAssetProcessed`) and add `contracts/events/examples/library.asset_processed.json` and `run.progress.library.json`
- [X] T004 [P] Create `services/api/config/library.yaml` (categories, quality weights and bands, sub-score tip triggers, retake tip catalog ids from `contracts/retake-tips.md`, duplicate, cluster and cutout thresholds, concurrency, segmenter model, `caps` block per data-model, one set with no tier) and add `runKindPrices.library_ingest: 0` to the 001 pricing config `config/platform.yaml`
- [X] T005 [P] Add i18n keys to `messages/id.json` and `messages/en.json`: `library.*` (nav, screens, categories, bands, tips title/body for all 11 ids, consent question and attestation `library.consent.attest.v1`, cross-border notice, progress `library.progress.*`, empty state) and `errors.LIBRARY_*`, `errors.SEARCH_UNAVAILABLE`; Bahasa written natively
- [X] T006 [P] Segmenter weights in `services/api/Dockerfile`: download `birefnet-general-lite` and `isnet-general-use` ONNX files at build with pinned sha256 into `/opt/models`, set `U2NET_HOME=/opt/models`, no runtime download. Implemented as `services/api/scripts/fetch_segmenter_models.py` (pinned sha256); the Dockerfile line belongs to 002 and is tracked in an `infra-followup` issue

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contract tests, models, tenant-scoped storage and search plumbing, run kind registration, permissions and demo policy that every story uses.

- [X] T007 [P] Contract test `services/api/tests/contract/test_library_asset_schema.py`: examples validate against `library-asset.v1`; pydantic `LibraryAsset` round-trips the example; schema and verbalization schema contain no `anyOf`, `oneOf`, `allOf`; category enums equal across both schemas, `config/library.yaml` and `messages/*.json`
- [X] T008 [P] Extend `scripts/lint-mcp-schemas.mjs` to also lint `contracts/library/*.json`, and `scripts/check-i18n.mjs` to require `library.category.*` for every category, `library.tip.<ID>.{title,body}` for every tip id and `errors.<CODE>` for every new code
- [X] T009 [P] Contract test `services/api/tests/contract/test_index_fields.py`: every field in `specs/003-smart-asset-library/contracts/assets-idx.library-fields.json` exists in `infra/data/search/assets-idx.json` with the same type and dims; no field named like a path, url, uploader or email; semantic config `sem` matches
- [X] T010 Pydantic models in `services/api/app/library/models.py` (`LibraryAsset` v1 exactly per schema, `SkuCluster`, `LibraryBatch`, `LibraryAssetView`, `LibraryAssetSummary`, request models from `contracts/openapi.library.yaml`, `to_view()` dropping `tenantId`, `files`, internal markers)
- [X] T011 Repository `services/api/app/library/repository.py` (Cosmos `assets`, every method takes `TenantContext` and uses the `/tenantId`,`/id` partition, `If-Match` on updates, queries for list pages, rolling 30-day count, active count, cluster members; no cross-partition queries)
- [X] T012 [P] Storage `services/api/app/library/storage.py` (paths via 001 `tenancy.blob_paths.resolve` for `originals`, `library`, `cutouts`; `put`, `delete_prefix`, `read_links(ctx, asset)` via 001 `issue_read_sas` 15 min, refusing quarantined or deleted assets)
- [X] T013 [P] Search `services/api/app/library/search/query_builder.py` (constructor requires `TenantContext`; validates tenant id regex; always emits `tenantId eq '<id>' and kind eq 'library'`; user-search, composition-eligible and similar variants; escaping of filter values) and `search/client.py` (`azure-search-documents` with managed identity, push upsert, delete, key lookup of `imageVector`, hybrid semantic query, vector query; retries; maps `SEARCH_UNAVAILABLE`)
- [X] T014 [P] Query builder test `services/api/tests/library/test_query_builder.py`: no way to build without context, tenant filter present in every variant, quotes in tenant or filter values cannot break out
- [X] T015 [P] Permissions `services/api/app/library/permissions.py` (`library.read` and `library.write` = `owner`, the only tenant role) registered in the 001 permission map; limits `services/api/app/library/limits.py` (caps from `library.yaml`, returns `LIBRARY_CAP_REACHED` details)
- [X] T016 [P] Error codes in `services/api/app/core/errors.py` per `contracts/error-codes.md`
- [X] T017 Register run kind `library_ingest` in `services/api/app/runs/kinds/library_ingest.py` (input validation, 0-credit estimate, usage summary fields, terminal reason `all_processed` or `partial`) wired to an empty Agent Framework workflow skeleton in `services/api/app/library/pipeline/workflow.py` (prepare, per-asset fan-out, cluster, index, finalize executors; workflow events mapped to `library.asset_processed` and `run.progress`)
- [X] T018 [P] Demo policy: add the library allowlist entries from research R13 to `lib/demo/demo.config.ts` (DELETE excluded) and mirror the rule in the api demo guard
- [X] T019 Index extension: merge `contracts/assets-idx.library-fields.json` fields and semantic config into `infra/data/search/assets-idx.json` (additive) and add post-provision extension step `infra/hooks/postprovision.d/31_library_index.py` (PUT additive; detect type conflicts and fail with the `--recreate-index` guidance; StepResult per 002 schema)
- [X] T020 Cross-tenant harness `services/api/tests/library/conftest.py` (two tenants A and B, repository, blob and search doubles as fixtures only, api client with 001 caller token fixture; `@pytest.mark.live` variant uses real `dev` and two test tenants)
- [X] T021 Api routes skeleton `services/api/app/api/v1/library.py` with all operations from `contracts/openapi.library.yaml` (thin, calling `LibraryService`), then regenerate `contracts/openapi/api.snapshot.json` with `scripts/export_openapi.py` and make the 001 snapshot test pass
- [X] T022 [P] Web Server Action shells `lib/actions/library/{batches,assets,skus,similar,limits}.ts` using `internalFetch` and the 001 `ActionResult` envelope, with types generated by `openapi-typescript`
- [X] T023 [P] Telemetry helpers `services/api/app/library/telemetry.py` (span names `jagarupa.library.*`, attributes tenant, run, assets, step, deployment, usage)

**Checkpoint**: contract tests, lint and typecheck green; `/api/v1/library/*` exists in the snapshot; the index extension step runs on `dev`.

---

## Phase 3: User Story 1 - Dump the gallery (Priority: P1) MVP

**Goal**: Bulk upload from the phone, live ingest, categorized grid.

**Independent Test**: quickstart section 3 steps 1 to 4 (upload 20 photos plus logo, live progress with reconnect, categories and thumbnails, HEIC and GPS handling, unsupported file, cap refusal).

- [X] T024 [US1] Batch service in `services/api/app/library/service.py`: `create_batch` (permission, caps, size and type checks, tenant-scoped sha256 lookup returning `exists`, create `uploaded` records and `library_batch`), `put_file` (re-hash received bytes, `LIBRARY_HASH_MISMATCH`, content sniff, strip GPS and camera serial EXIF with `piexif`, then write to `originals`), `commit_batch` (missing files to `failed/upload_incomplete`, admission of `library_ingest`, returns `202 {runId}`), `reingest(ctx, asset_id)` (single-asset run for `failed` assets, FR-024)
- [X] T025 [P] [US1] BFF Route Handler `app/api/v1/library/batches/[batchId]/files/[assetId]/route.ts` (PUT, `proxyToBackend` request stream mode, `dynamic = "force-dynamic"`, same-origin check, no buffering, 60 s timeout)
- [X] T026 [P] [US1] Client helpers `lib/library/downscale.ts` (createImageBitmap with orientation, OffscreenCanvas fallback canvas, 2048 px, JPEG 0.88 or PNG with alpha, HEIC passthrough at most 10 MB), `lib/library/hash.ts` (SHA-256), `lib/library/upload-queue.ts` (XHR PUT with progress, 2 parallel, 3 retries with backoff)
- [X] T027 [US1] Hook `lib/hooks/use-library-upload.ts` (select, downscale, declare batch via Server Action, upload queue, commit, then subscribe to `use-run-events` for the run; leave-page guard)
- [X] T028 [US1] Pipeline step `services/api/app/library/pipeline/normalize.py` (pillow-heif, exif_transpose, sRGB, derivatives without EXIF, working copy 2048 px, thumbnail 512 px WebP, write to `library`)
- [X] T029 [P] [US1] Pipeline step `pipeline/safety.py` (Content Safety image analysis, thresholds 0/2/4, retries then fail closed `safety_unavailable`, quarantine audit entry `library.asset_quarantined`)
- [X] T030 [P] [US1] Pipeline step `pipeline/metrics.py` (Laplacian variance blur, exposure histogram, resolution, pHash, k-means dominant colors in CIELAB, quality score and band from `library.yaml`)
- [X] T031 [US1] Pipeline step `pipeline/verbalize.py` (`chat` deployment, `reasoning_effort` from `CHAT_REASONING_EFFORT`, strict JSON schema from `contracts/library/verbalization.v1.schema.json`, 1536 px input, prompt forbids identifying people (no face analysis anywhere, FR-043), logo slot hint, retry then `chat-fallback` at `FALLBACK_REASONING_EFFORT`, phone and email redaction post-filter, `user="<tenantId>:<runId>"`, usage capture)
- [X] T032 [P] [US1] Pipeline step `pipeline/embed.py` (Vision `retrieval:vectorizeImage` 2024-02-01 model 2023-04-15 with Entra token, `embed` text vector over name, variant, captions, tags, category label; image failure sets `pending`)
- [X] T033 [US1] Pipeline step `pipeline/index.py` (build `kind: library` documents per data-model, upsert primaries, remove non-primaries, set `indexState`) and complete `pipeline/workflow.py` for US1 steps with bounded concurrency, per-asset `library.asset_processed` events and `jagarupa.library.*` spans with usage per step (T023)
- [X] T034 [US1] Seller screens `app/(seller)/app/library/page.tsx` (grid by category with counts, badges, paging, empty state, FAB "Tambah foto") and `app/(seller)/app/library/upload/page.tsx` (Ambil foto, Pilih dari galeri, logo slot, per-file bars, cross-border notice, live ingest timeline with batch counter, "Proses ulang" on failed cards calling `reingest`)
- [X] T035 [P] [US1] Components `components/library/{asset-card,asset-grid,upload-panel,ingest-timeline,library-empty-state}.tsx` (upload panel accepts drag and drop on desktop viewports, Fluent 2 pure flat, focus-ring, 44 px targets, alt text from caption, i18n only)
- [X] T036 [P] [US1] Add "Pustaka" to the seller bottom nav in `lib/nav/`
- [X] T037 [US1] Cross-tenant tests part 1 in `services/api/tests/library/test_cross_tenant.py`: batch put and commit with another tenant's batch or asset id return 404; list returns only own assets; sha256 `exists` never matches another tenant's file

**Checkpoint**: US1 independently demoable on `dev`.

---

## Phase 4: User Story 2 - Photo coach (Priority: P1)

**Goal**: Quality bands, Bahasa retake tips, retake and replace.

**Independent Test**: quickstart section 3 step 4 (blurry photo banded poor with RT-BLUR; retake flow replaces the old asset after confirmation).

- [X] T038 [US2] Tip selection in `pipeline/metrics.py` and `pipeline/verbalize.py` merge: code triggers from `library.yaml` plus model `retakeTipIds`, deduplicated, ordered by severity, max 3, only for fair and poor
- [X] T039 [P] [US2] Components `components/library/{quality-badge,retake-tips}.tsx` (band label and sub-scores, tip list with "Foto ulang")
- [X] T040 [US2] Retake flow: `create_batch` accepts `retakeOf` with exactly one file (`lineage.source = retake`); detail screen offers "Ganti foto lama" when the new score is higher and deletes the old asset after confirmation (non-demo only; demo keeps both)
- [X] T041 [US2] Quality band filter "Perlu foto ulang" in list query and filter sheet
- [X] T042 [US2] Calibration script `services/api/scripts/calibrate_library.py` over `services/api/seed/library/validation/` with a labels file; writes suggested thresholds for quality bands, duplicates, clusters and cutouts; record chosen values in `config/library.yaml` with a version bump

---

## Phase 5: User Story 3 - Products and duplicates (Priority: P1)

**Goal**: Duplicate groups, SKU clusters, merge, split, overrides, sticky user edits.

**Independent Test**: quickstart section 3 steps 4 and 6 (4 products, duplicate badge, merge, split, bukan duplikat, edits survive a new upload).

- [X] T043 [US3] Pipeline step `pipeline/dedupe.py` (same-batch plus index kNN candidates with tenant filter, thresholds from `library.yaml`, primary selection, `notDuplicateOf` respected, status `duplicate` for non-primaries)
- [X] T044 [US3] Pipeline step `pipeline/cluster.py` (fan-in: join existing clusters by kNN neighbours and name similarity, agglomerative grouping inside the batch, cluster naming and variants, cover selection, user-set memberships as hard constraints)
- [X] T045 [US3] Service operations in `service.py`: move asset to product, rename, set cover, merge (target wins, members moved, sources deleted), split (new cluster from selected assets, name from descriptions), duplicate `make_primary` and `not_duplicate`; index updates inline with stale fallback; audit `library.sku_merged`, `library.sku_split`, `library.duplicate_overridden`
- [X] T046 [P] [US3] Screens `app/(seller)/app/library/products/[skuId]/page.tsx` and grid toggle "Kategori | Produk"; components `components/library/{product-merge-dialog,product-split-dialog,duplicate-group}.tsx`
- [X] T047 [US3] Cross-tenant tests part 2: merge, split, rename, move and duplicate override with another tenant's ids return 404 and change nothing

---

## Phase 6: User Story 4 - Product cutouts (Priority: P2)

**Goal**: Original-pixel cutouts with status for product and packaging assets.

**Independent Test**: upload product photos on plain and busy backgrounds; detail shows cutout preview with status and reasons; files under the tenant path in `cutouts`.

- [X] T048 [US4] Pipeline step `pipeline/segment.py` (rembg session per model loaded once, single-thread executor, 1024 px inference, mask upscaled, alpha on original working pixels, checks per research R9 with reason codes, PNG to `cutouts`, dominant colors recomputed on the cutout) and `pipeline/metrics.finalize_quality` (framing from cutout ratio, bbox and model framing; final score and band before dedupe)
- [ ] T049 [US4] Spike and budget check: measure segmentation latency and memory on `ca-jr-api` for both models with 10 validation photos; switch `SEGMENTER_MODEL` default if over 4 s per image; record results in `specs/003-smart-asset-library/research.md` R9
- [X] T050 [P] [US4] Component `components/library/cutout-preview.tsx` (checkerboard, status and reasons)
- [X] T051 [US4] Recategorization to product or packaging triggers a single-asset `library_ingest` (`reason: reingest`) that produces the cutout; re-ingest keeps user-edited fields

---

## Phase 7: User Story 5 - People photos with consent (Priority: P2)

**Goal**: Consent status per asset gating composition eligibility.

**Independent Test**: staff photo flagged `unknown` and excluded from composition-eligible results; grant makes it eligible; decline keeps it excluded.

- [X] T052 [US5] Consent logic in `service.py`: initial status from people count and staff/owner category, `set_consent` with attestation key, actor and time, audit `library.consent_changed`, index update of `consentStatus`
- [X] T053 [P] [US5] Component `components/library/consent-card.tsx` (question, attestation text, Ya / Tidak, current status)
- [X] T054 [US5] Composition-eligible filter in `query_builder.py` and `LibraryService.find_similar(..., composition_eligible=True)`; test `services/api/tests/library/test_eligibility.py` proving `unknown`, `declined`, `needs_review`, duplicates and deleted assets are excluded (SC-010)
- [X] T055 [P] [US5] Extend the 001 cross-border notice text in `messages/*.json` (`notice.processing.*`) to name library processing (East US 2, East US) and derived data in Sweden Central

---

## Phase 8: User Story 6 - Browse, search, edit, delete (Priority: P2)

**Goal**: Filters, hybrid semantic search, tag editing, delete with purge.

**Independent Test**: quickstart section 3 step 5 and section 6 (search relevance, edit reflected in search, delete purges within 1 minute).

- [X] T056 [US6] List and search in `service.py` (record-store paging without `q`; hybrid semantic query with `q`; all filters from the OpenAPI list operation; group counts; read links for thumbnails only)
- [X] T057 [US6] Asset update in `service.py` (`If-Match`, `userEdited` marking, cluster move validation, text re-embed when name, variant, tags or category change, inline index update)
- [X] T058 [US6] Delete in `service.py` (tombstone, `purgeState: pending`, delete blobs under the asset prefix in three containers, delete index doc, last-member cluster removal, audit `library.asset_deleted`; demo refused)
- [X] T059 [US6] Reconciler `services/api/app/library/reconciler.py` started with the api lifespan (every 60 s: stale index re-push, pending purges, batch expiry, quarantine 30-day purge, image vector retries) and `services/api/scripts/reindex_library.py` (`--tenant`, `--all`)
- [X] T060 [P] [US6] Seller detail `app/(seller)/app/library/[assetId]/page.tsx` (image, captions, text read, colors, scores, tips, product, duplicates, people, tags, history, edit sheet, delete with confirmation) and `components/library/filter-sheet.tsx`, search field on the grid
- [X] T061 [US6] Safety confirm operation for severity-2 assets (`safety-confirm`, audit `library.safety_confirmed`) and its button in the detail view
- [X] T062 [US6] Cross-tenant tests part 3: get, patch, delete, consent, safety confirm, reingest and read links with another tenant's asset id return 404; search results never contain other-tenant ids (live variant queries the real index)
- [X] T067 [US6] Permission and demo test `services/api/tests/library/test_permissions.py`: every write operation requires `library.write` (owner); a demo session delete is refused with `DEMO_READ_ONLY` while demo uploads, edits, consent and product operations succeed (FR-047, FR-048)

---

## Phase 9: User Story 7 - Find similar (Priority: P2)

**Goal**: "Mirip ini" and the stable service function for later features.

**Independent Test**: quickstart section 3 step 5 (same-product asset in top 5 within 3 s; text-only fallback when the image vector is missing; no other-tenant results).

- [X] T063 [US7] `LibraryService.find_similar(ctx, *, asset_id, text, categories, composition_eligible, limit)` (key lookup of `imageVector` with tenant check, RRF of image and text vector queries, exclusion of self and duplicate group, `mode: text_only` fallback) and the `/similar` route
- [X] T064 [P] [US7] Component `components/library/similar-strip.tsx` and "Mirip ini" action on the detail screens
- [X] T065 [US7] Cross-tenant test part 4: similar on another tenant's asset returns 404; similar results for tenant A never contain tenant B ids even when B has near-identical images (live on `dev`)

---

## Phase 10: User Story 8 (removed)

Removed by descope (2026-09-30): T066 (console pages) and T068 (enterprise blob layout check); T067 rewritten as the owner-only permission and demo test in Phase 8.

---

## Phase 11: Polish and Cross-Cutting Concerns

- [X] T069 [P] Seed data: fictional, consented images and `manifest.json` in `services/api/seed/library/{t-umkm-busari,validation}/`; `services/api/scripts/seed_demo_library.py` (idempotent via seeded count) and post-provision step `infra/hooks/postprovision.d/60_seed_library.py`
- [X] T070 [P] E2E `e2e/library.spec.ts` (demo login Bu Sari, upload 3 validation photos, wait for 3 `library.asset_processed`, open detail, "Mirip ini"; no image-engine call) added to the 002 main/manual Playwright project
- [X] T071 [P] Docs: `.agent/docs/` (architecture: library slice and ingest workflow; backend: library api; folder structure) and `docs/architecture/overall-flow.md` diagram 2 note on the library ingest steps; no em dashes
- [ ] T072 Run quickstart sections 1 to 7 on `dev`; run the SC-002 hallway test (5 non-technical users on phones) and record measured SC-001 to SC-008 and SC-012 values in `specs/003-smart-asset-library/quickstart.md` results section; tune `config/library.yaml` if a target is missed
- [X] T073 Update `.agent/memory/YYYY-MM-DD.md` and `.agent/memory/README.md` with the session summary

---

## Phase 12: Convergence (added by speckit.converge, 2026-09-30)

Remaining work found after implementation; each needs the `dev` environment (feature 002) or assets that cannot be produced in the repo.

- [ ] T074 [US6] [US7] Implement the `@pytest.mark.live` cross-tenant suite bodies in `services/api/tests/library/test_cross_tenant.py` (two dev test tenants, real `assets-idx` queries and read links) and run it on main and manually (FR-050, SC-009)
- [ ] T075 [P] Add fictional, consented demo photos (about 20 plus logo) to `services/api/seed/library/t-umkm-busari/` and list them in `manifest.json`; run `scripts.seed_demo_library` on `dev` (FR-055)
- [ ] T076 [P] Once 002 lands `infra/data/search/assets-idx.json`, merge the fields of `contracts/library/assets-idx.library-fields.json` into it (the `31-library-index.py` step already merges at post-provision time) and make `tests/contract/test_index_fields.py::test_base_index_is_compatible` run unskipped; add `ENV U2NET_HOME=/opt/models` and `RUN python -m scripts.fetch_segmenter_models` to `services/api/Dockerfile` (owned by 002)

## Dependencies & Execution Order

- Setup (T001 to T006) first; Foundational (T007 to T023) blocks every story.
- US1 (T024 to T037) is the MVP and blocks US2, US3, US4 (they extend the pipeline and screens it creates).
- US2, US3, US4, US5 can proceed in parallel after US1 (different pipeline steps and components; `service.py` edits are sequential within a developer or split by function).
- US6 depends on US1; its delete and reconciler are needed before US2's "Ganti foto lama" is completed (T040 uses T058).
- US7 depends on US1 (vectors in the index) and US5 (composition-eligible filter).
- T067 depends on T024, T045, T052 and T058 (all write operations exist).
- Cross-tenant tests: T037, T047, T062, T065 grow one suite (`test_cross_tenant.py`); all must be green before merge.
- Polish after the stories it documents or tests.

## Parallel Example: Foundational

```text
T007 schema contract test | T008 lint and i18n scripts | T009 index field test
T012 storage | T013 search client and query builder | T015 permissions and limits | T016 errors
T018 demo allowlist | T022 Server Action shells | T023 telemetry
```

## Implementation Strategy

1. MVP: Phases 1 to 3 (upload, ingest with categories and quality score, grid, live progress, isolation part 1). Demo "dump the gallery" works.
2. Add US2 and US3 (photo coach, products and duplicates): completes the demo storyline.
3. Add US4, US5, US6, US7 (cutouts, consent, search and edit, find similar): unlocks features 004, 006 and 011.
4. Polish.

## Notes

- Keep BFF routes transport-only; the file PUT is the only new Route Handler.
- Never add tenant ids to bodies, queries, events or index documents beyond `tenantId` used for filtering.
- Thresholds are data: change `config/library.yaml`, not code.
- No em dashes in code, comments, copy or docs.

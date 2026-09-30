# Implementation Plan: Smart Asset Library

**Branch**: `003-smart-asset-library` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-smart-asset-library/spec.md`

## Summary

Give UMKM sellers (the only product; banking / enterprise hard-removed 2026-09-30) a self-organizing library of the tenant's own photos. Uploads are declared as a batch (caps, types, sizes and content-hash dedupe checked before any bytes move), then each file is streamed through one BFF Route Handler to the api, stored in Indonesia Central (`originals`, `library`, `cutouts`, tenant paths per 001) and processed by run kind `library_ingest` (0 credits) on the 001 run lifecycle with resumable progress events. A new Agent Framework workflow per run fans out per asset: normalize (orientation, HEIC, GPS strip, working copy, thumbnail), Content Safety screen, code metrics (blur, exposure, resolution, pHash, dominant colors), `gpt-6-luna` `xhigh` verbalization with a strict 08 section 2.1 schema (fallback `gpt-6-sol` `high`), Azure Vision 4.0 image vector (East US), `text-embedding-3-large` text vector, duplicate grouping, rembg BiRefNet CPU cutouts; fan-in to SKU clustering and push indexing into the shared `assets-idx` (Sweden Central, additive fields, `tenantId` filter always injected by a context-bound query builder). The seller PWA (mobile-first, also usable on desktop with drag and drop) gets a library grid (category or product), filters, hybrid semantic search, detail with tag editing, consent attestation, retake tips and "Foto ulang", merge and split of products, duplicate overrides, delete with purge, and "Mirip ini". The `LibraryAsset` v1 record, the verbalization schema, the progress event and the api surface are frozen contracts; a stable `find_similar` service function is ready for 004, 006 and 011. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: Api (new): `pillow-heif`, `imagehash`, `numpy` (existing transitively, pinned), `piexif`, `rembg[cpu]` with `onnxruntime`, `azure-search-documents` (>= 11.6, vector and semantic queries), `azure-ai-contentsafety`, `rapidfuzz` (name similarity); existing: FastAPI, `agent-framework-core`, `openai` (Azure, Entra token provider), `azure-identity`, `azure-cosmos`, `azure-storage-blob`, `httpx` (Vision REST), `pydantic`, `azure-monitor-opentelemetry`. Web: existing `next-intl`, Radix/shadcn primitives, `components/ui`, `components/data/*`, `lib/bff/proxy.ts`, `lib/hooks/use-run-events.ts`; no new web dependency (downscale with `createImageBitmap` and `OffscreenCanvas`, hashing with `crypto.subtle`).

**Storage**: Cosmos `jr/assets` (HPK `/tenantId`, `/id`): `library_asset`, `sku_cluster`, `library_batch` docs; 001 `runs`, `events`, `audit`, `usage_ledger` reused. Blob `stjrdev{token}` containers `originals`, `library`, `cutouts` (prefix `<tenantId>/library/<assetId>/`). AI Search `assets-idx` (Sweden Central) extended additively for `kind: library`.

**Testing**: PR (no Azure): pytest contract tests (OpenAPI snapshot, event schema and examples, `library-asset.v1` and `verbalization.v1` examples and pydantic round-trip, index field contract, flat-schema lint, i18n parity), query builder tenant-filter test, cross-tenant api suite with repository/blob/search doubles (fixtures only, 001 precedent). Live (main/manual): `@pytest.mark.live` cross-tenant suite on `dev`, Playwright happy path extended with a 3-photo upload (no image-engine call).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `chat`, `chat-fallback`, `embed`, Content Safety); Vision `ai-jr-eus-*` (East US); Search `srch-jr-dev-*` (Sweden Central). Mid-range Android Chrome and iOS Safari for the PWA; desktop Chromium/Edge for the same PWA on wide viewports.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: 20 photos + logo ingested within 2 minutes (first card within 30 s); search p95 under 2 s, find similar p95 under 3 s; segmentation at most about 4 s per image on 1 vCPU; index freshness under 10 s after edits; purge under 1 minute.

**Constraints**: browser never talks to FastAPI or writes to Blob; tenant only from the session; `chat` at `xhigh`, Sol at most `high`; images to models at most 1536 px; no face recognition; no pixels, paths or personal data in the index; api memory 2 GiB (segmenter weights at most about 250 MB loaded once); PWA first-load JS budget 200 KB; Bahasa default with English toggle; Fluent 2 pure flat; no em dashes.

**Scale/Scope**: hackathon: 1 demo tenant (`t-umkm-busari`) plus a handful of pilot testers; up to 300 assets per tenant; batches up to 30 files; 7 active user stories (US8 removed by descope), 55 FRs active (none removed), 71 active tasks (T066 and T068 removed), 4 new pages (grid, upload, detail, product), about 17 api operations.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Batch creation, commit, list, detail, edits, consent, products, duplicates, similar and delete are Server Actions in `lib/actions/library/` calling `internalFetch`. The only new Route Handler is the file `PUT` (a URL is required for a streamed body with upload progress), a transport-only `proxyToBackend` stream. Ingest is a background run returning `202 {runId}`; progress uses the existing `app/api/v1/runs/[id]/events` SSE. No credentials in client code. Images are displayed through per-blob read links (see Complexity Tracking). | Pass (justified interpretation) |
| II | Tenancy From the Token | No tenant in bodies, queries, paths or events; api `TenantContext` from 001. Cosmos pk `/tenantId` first; blob paths via the 001 helper; read links per blob, 15 min, after tenant check; `LibrarySearchQuery` can only be built from a `TenantContext` and always injects `tenantId` plus `kind`; tenant ids regex-validated before interpolation. Cross-tenant negative tests for every operation incl. search, find similar and read links (FR-050). Ingest goes through admission and the weighted fair queue; 0-credit reserve and settle entries per 001. | Pass |
| III | Rules as Data, Code Before Models | Categories, quality weights and bands, retake tips, duplicate, cluster and cutout thresholds and library caps are versioned YAML (`config/library.yaml`; the 0-credit price in the 001 pricing config `config/platform.yaml`); there is no tier field or branch anywhere. Code metrics run before model calls. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Cutouts are produced by rembg BiRefNet from the seller's original pixels plus alpha (no regenerated pixels), stored in `cutouts` with bbox and ratio for later composite-back and fidelity checks; no reliance on model transparency. | Pass |
| V | Brand Guardian Order | No Guardian verdicts here. Ingest follows the same order: deterministic code checks first, one Luna `xhigh` call per asset, Sol only as fallback. Content Safety thresholds exactly as V (0 pass, 2 flag `needs_review`, 4+ quarantine). | Pass |
| VI | Exact Text Is Typeset | No text rendering; the logo is stored and never sent to an image model (only to the vision describer for categorization, which is not an image model reference). | Pass |
| VII | Anti AI-Slop by Construction | This feature is the library-first foundation; UI uses real library photos, Fluent 2 pure flat, no gradients, sparkle icons or emoji icons; retake tips written natively in Bahasa. | Pass |
| VIII | Channel Packs | Not touched (no export). Working copies keep full-quality pixels for later channel packs; GPS and camera serial EXIF are removed at ingest (stricter than VIII, which applies at export). | N/A |
| IX | Model and Cost Ceilings | `chat` = `gpt-6-luna` `xhigh`; fallback `chat-fallback` = `gpt-6-sol` `high`; no Astra, no `max`; `embed` for text vectors; no image engine calls. Ingest is 0 credits by explicit decision (clarification) with library caps; usage recorded on the run and in telemetry; about USD 0.003 per photo estimated. | Pass |
| X | Observability and Auditability | Spans `jagarupa.library.*` with tenant, run, asset counts, step latencies, deployment and usage; model and segmenter versions stored on each asset for the later audit record; audit entries for delete, consent, quarantine, safety confirm, merge, split, duplicate overrides. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos, Blob, Search, Foundry, Vision, Content Safety; no new secrets. Content Safety image screen before any other model call (G4 layer). Originals, working copies, cutouts and records stay in Indonesia Central; pixels to East US 2 and East US for processing and derived text and vectors in Sweden Central are disclosed on the upload screen and in the 001 notice. People consent tags gate composition eligibility; no face recognition or face embeddings; phone and email patterns redacted from descriptions. Demo sessions: explicit allowlist additions, delete refused, demo seed data fictional and consented. | Pass |
| XII | Bahasa First, i18n | All copy (categories, bands, tips, consent attestation, errors, progress) in `messages/{id,en}.json` from the first commit; Bahasa source text written natively; seller app mobile-first (upload in 3 taps), responsive on desktop. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen in Phase 1 (LibraryAsset v1, verbalization v1, event addition, OpenAPI fragment, index fields, error codes, tip catalog) before parallel implementation; PR runs contract, flat lint, i18n parity, query builder and cross-tenant tests without Azure; live suite and e2e on `dev` only on main/manual; no mock mode (doubles are test fixtures only). | Pass |
| XIV | No Em Dashes | Checked by `scripts/check-no-em-dash.sh` (001) and the pre-commit grep on specs. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; one justified interpretation (I, image display links) and one inherited test-fixture practice recorded below.

## Project Structure

### Documentation (this feature)

```text
specs/003-smart-asset-library/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── library-asset.v1.schema.json
│   ├── verbalization.v1.schema.json
│   ├── run-event.library.patch.json
│   ├── openapi.library.yaml
│   ├── assets-idx.library-fields.json
│   ├── retake-tips.md
│   ├── error-codes.md
│   └── examples/
├── checklists/
└── tasks.md
```

### Source Code (repository root)

```text
app/
├── (seller)/app/library/
│   ├── page.tsx                         # grid (Kategori | Produk), filters, search, FAB
│   ├── upload/page.tsx                  # camera, gallery, logo slot, progress, live timeline
│   ├── [assetId]/page.tsx               # detail, edit sheet, consent, retake, Mirip ini
│   └── products/[skuId]/page.tsx        # rename, cover, merge, split
└── api/v1/library/batches/[batchId]/files/[assetId]/route.ts   # streamed PUT proxy (only Route Handler)

components/library/                      # asset-card, asset-grid, filter-sheet, upload-panel,
                                         # ingest-timeline, quality-badge, retake-tips, consent-card,
                                         # cutout-preview, similar-strip, product-merge-dialog,
                                         # product-split-dialog, duplicate-group, library-empty-state
                                         # (upload-panel includes desktop drag and drop)
lib/
├── actions/library/                     # batches, assets, skus, similar, limits (Server Actions)
├── library/{downscale,hash,upload-queue}.ts
├── hooks/use-library-upload.ts
├── demo/demo.config.ts                  # allowlist additions (R13)
└── nav/                                 # "Pustaka" entry (seller bottom nav)
messages/{id,en}.json                    # library.*, errors.LIBRARY_*

contracts/
├── library/{library-asset.v1,verbalization.v1}.schema.json
├── events/run-event.v1.schema.json      # + library.asset_processed
├── events/examples/library.*.json
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/library.py                # routes (thin)
│   ├── library/
│   │   ├── models.py                    # pydantic LibraryAsset v1, SkuCluster, Batch, views
│   │   ├── repository.py                # Cosmos, tenant-first, ETags
│   │   ├── storage.py                   # blob paths via tenancy.blob_paths, read links
│   │   ├── service.py                   # batches, edits, consent, products, duplicates, delete, find_similar
│   │   ├── permissions.py               # library.read / library.write (owner)
│   │   ├── limits.py                    # library caps
│   │   ├── reconciler.py                # stale index, purge, expiry, vector retries
│   │   ├── pipeline/{normalize,safety,metrics,verbalize,embed,dedupe,segment,cluster,index}.py
│   │   ├── pipeline/workflow.py         # Agent Framework workflow builder (fan-out, fan-in)
│   │   └── search/{query_builder,client}.py
│   ├── runs/kinds/library_ingest.py
│   └── core/errors.py                   # + LIBRARY_* codes
├── config/library.yaml                  # + caps; library_ingest price 0 in the 001 pricing config `config/platform.yaml`
├── seed/library/{t-umkm-busari,validation}/
├── scripts/{seed_demo_library.py,reindex_library.py}
└── tests/{contract,library}/

infra/
├── data/search/assets-idx.json          # + library fields (additive)
└── hooks/postprovision.d/{31_library_index.py,60_seed_library.py}
services/api/Dockerfile                  # + segmenter weights (pinned sha256), U2NET_HOME
e2e/library.spec.ts                      # 3-photo upload on dev (main/manual)
```

**Structure Decision**: Follow 001's vertical slices: a new `library` slice in the api (routes thin, logic in `app/library`), a run kind for ingest, Server Actions in `lib/actions/library`, shared UI in `components/library` used by the seller route group. Contracts go to the repo-level `contracts/` directory so CI and later features share one copy. Infra changes are data only (index fields, post-provision extension steps, Dockerfile layer); no Bicep change is needed because 002 already provisions containers, roles and endpoints.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| I (interpretation): the browser loads thumbnails, working images and cutouts from Blob through per-blob, read-only, 15-minute links issued by the api | Constitution II explicitly prescribes "SAS tokens per blob, short-lived" and 001 R6 built the helper and 002 set Blob CORS to `GET, HEAD` from the web origin only; grids of 30 thumbnails would otherwise stream every image byte through web and api | Proxying image bytes through the BFF doubles egress and latency on 4G and loads the single api replica; no listing, write or delete access is ever given to the browser |
| Test doubles for Cosmos, Blob and Search in `services/api/tests` (inherited from 001) | Contract and cross-tenant tests must run on every PR without Azure (XIII) | Emulators lack HPK and Search; doubles are fixtures only, never a runtime mode, and the same tests run live against `dev` on main |

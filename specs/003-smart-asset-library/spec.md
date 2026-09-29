# Feature Specification: Smart Asset Library

**Feature Branch**: `003-smart-asset-library`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Smart Asset Library for both tiers (UMKM hero). Mobile bulk upload of 3 to 20+ phone photos plus logo; originals stored in Blob (Indonesia Central) with consent tags; ingest pipeline as background job with progress events: GPT-6 Luna vision verbalization and auto-categorization (product, logo, store, staff, prop, packaging, lifestyle...) using the 08 section 2.1 tag schema, SKU clustering, dedupe (pHash + Azure Vision multimodal embeddings 4.0), quality score (blur, light, resolution, framing) with Bahasa retake tips, product segmentation to cutouts (rembg/BiRefNet CPU in api) stored in `cutouts`, people consent tags; push-mode AI Search index `assets-idx` (tenant_id filter injected server-side, hybrid + semantic ranker, text-embedding-3-large on verbalization, image vector); library UI (grid by category/SKU, filters, detail with tags edit, merge/split SKU cluster, delete, retake guidance), find-similar ("more like this") in-app; LibraryAsset record contract frozen for later features (composition references, brand kit, MCP find_similar_assets in 011). Enterprise tier: same library for campaign assets. Cross-tenant isolation tests. Out of scope: brand kit synthesis (004), MCP server (011)."

## Context

The Smart Asset Library is the seller's reusable, searchable "brand memory": the UMKM hero moment of the demo ("dump the gallery") and the library-first foundation that every later generating feature composes from (constitution VII, IV). It depends on feature 001 (tenancy from the session, roles, the run lifecycle with resumable progress events, credits ledger, fair queue, tenant-scoped storage path helper with short-lived per-file read links, audit entries, i18n, the two surfaces) and feature 002 (the `dev` environment: storage containers `originals`, `library`, `cutouts`; data container `assets` partitioned by tenant then id; the search index `assets-idx` in Sweden Central with a filterable tenant field, a text vector and an image vector; the Vision resource in East US; the `chat` and `chat-fallback` model deployments and `embed`; app identities and roles; the post-provision extension point).

Sources of truth: `docs/research/business/08-differentiation.md` section 2.1 (tag schema), `docs/research/technical/14-multimodal-rag.md` (push-mode index, hybrid plus semantic, image vector), `19-auto-brand-kit-and-umkm-flow.md` (ingest, segmentation, fidelity inputs, isolation), `20-anti-ai-slop.md` (library-first), `21-region-placement.md` (Vision East US, Search Sweden Central, what leaves Indonesia), `docs/research/business/07-umkm-segment.md` and `03-personas-and-jtbd.md` (personas, UX, consent), `docs/deployment/00-conventions.md`, constitution v1.0.0.

Terms used below:

- **Library asset**: one uploaded image (photo or logo) in a tenant's library, with its derived working copy, thumbnail, tags, scores and optional product cutout.
- **Ingest**: the background processing of newly uploaded assets (normalize, safety screen, describe and categorize, score quality, fingerprint, find duplicates, cut out products, group into products, make searchable), reported live as run progress events.
- **Verbalization**: a short structured description of the image written by the vision model in Bahasa Indonesia and English, used for categorization, search and later composition.
- **SKU cluster** ("Produk" in the UI): a group of library assets that show the same sellable product (same item, possibly different angles or variants); for enterprise it groups assets of the same product line or campaign.
- **Duplicate group**: assets that are the same photo or a near-identical shot; one is the primary, the others are hidden duplicates.
- **Cutout**: the product's original pixels with a transparent background, produced by segmentation, stored for later composite-back.
- **Retake tip**: a stable, catalogued, localized piece of advice (for example "Foto ulang dekat jendela, pagi hari") attached to a low-quality asset.
- **Consent status**: for assets that show people, whether the seller confirmed that the people shown agreed to their photo being used (`unknown`, `granted`, `declined`; `not_applicable` when no people are detected).
- **Find similar**: "Mirip ini" / "More like this": assets from the same tenant ranked by visual and descriptive similarity to a chosen asset.

## Clarifications

### Session 2026-09-30

- Q: How are photos that show people handled by default, and how is consent recorded? → A: Assets with detected people get consent status `unknown` and are visible in the library but excluded from composition references and find-similar results offered for composition until the seller (or an enterprise Marketing or Designer member) confirms consent per asset with an attestation tap; `declined` assets stay excluded; no face identification or face embeddings are ever created (assumed, pending user review).
- Q: Does library ingest consume credits, and what bounds its cost? → A: Ingest costs 0 credits (like the brand kit in doc 19) but is bounded by configurable per-tier caps: at most 30 files per upload batch, UMKM at most 300 active library assets and 150 ingested photos per rolling 30 days, enterprise at most 5000 active assets and 2000 per 30 days; actual model usage is still recorded on the run (assumed, pending user review).
- Q: What does deleting a library asset remove? → A: Hard delete of every stored file (original, working copy, thumbnail, cutout) and the search entry within 1 minute, keeping only a minimal tombstone record (id, content hash, category, deleted by, deleted at) so audit lineage of already approved outputs stays resolvable; no restore (assumed, pending user review).
- Q: What may demo sessions do in the library? → A: Demo sessions may upload, re-ingest, edit tags, set consent, and merge or split products (needed for the live "dump the gallery" demo); deleting assets stays refused with the demo read-only message; each demo tenant is seeded with a fictional, consented starter library (assumed, pending user review).
- Q: How are duplicates handled automatically? → A: Exact and near-identical duplicates are grouped automatically and reversibly: the best-quality shot stays primary and visible, the others are hidden behind a "n duplikat" badge, excluded from search and find-similar, and never deleted without the user's action; the user can mark "bukan duplikat" to split them out (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Dump the gallery: bulk upload with a live, auto-organized library (Priority: P1)

Bu Sari opens the seller app on her mid-range Android phone, taps "Tambah foto", picks 20 messy photos from her gallery (products, a logo, her store front, a chili prop, some duplicates, a blurry shot) and taps "Unggah". She can also take photos with the camera, and there is a dedicated "Logo" slot. Photos are shrunk on the phone before sending to save data. Each photo shows an upload progress bar; once uploaded, the library shows a live timeline: cards appear one by one as each photo is processed, sorted into categories (Produk, Kemasan, Logo, Toko, Staf, Properti, Gaya hidup, ...), with the batch progress (for example "12 dari 20 selesai"). If the connection drops, the progress resumes where it left off. Within about two minutes the whole gallery is organized.

**Why this priority**: This is the UMKM hero demo moment and the input for everything else (brand kit 004, composition 006). Without it no later feature can be library-first.

**Independent Test**: Sign in as the demo UMKM tenant on a phone-sized viewport, upload 20 prepared photos plus a logo, and verify every photo ends in a terminal state with a category, thumbnail and quality band, with live progress visible throughout and after a forced reconnect.

**Acceptance Scenarios**:

1. **Given** a signed-in UMKM owner on the library screen, **When** they select 20 photos and a logo and tap upload, **Then** each file shows upload progress, the upload completes in at most 3 taps from the library screen, and a processing run starts automatically with its progress visible on the same screen.
2. **Given** an ingest run in progress, **When** each photo finishes processing, **Then** its card appears in the grid under its category with thumbnail, category label and quality band, and the batch counter advances.
3. **Given** an ingest run in progress, **When** the phone loses connectivity or the progress stream closes, **Then** on reconnect the screen replays the missed progress and continues without duplicating cards.
4. **Given** a batch containing a HEIC photo, a rotated photo and a photo with GPS location data, **When** ingest completes, **Then** the stored copies are correctly oriented, viewable in the browser, and no location data is kept.
5. **Given** a batch with an unsupported file (for example a PDF) or a file over the size limit, **When** the user uploads, **Then** that file is rejected with a clear Bahasa message naming the file and the rest of the batch continues.
6. **Given** a photo that the safety screen rates as severe (severity 4 or above), **When** ingest reaches it, **Then** it is quarantined: not shown in the grid thumbnails, not searchable, not usable, and the user sees a neutral Bahasa explanation.
7. **Given** a UMKM tenant at its library or monthly ingest cap, **When** the user tries to upload more, **Then** the upload is refused before transfer with a message stating the limit and how to free space.

---

### User Story 2 - Photo coach: quality score and Bahasa retake tips (Priority: P1)

Each processed photo gets a quality score from 0 to 100 built from sharpness (blur), light (exposure), resolution and framing, shown as a simple band ("Bagus", "Cukup", "Perlu foto ulang"). Poor photos show one to three concrete Bahasa retake tips, for example "Foto buram. Pegang HP dengan dua tangan dan ketuk layar untuk fokus" or "Terlalu gelap. Foto ulang dekat jendela, pagi hari". From the tip the seller taps "Foto ulang" to open the camera; the new photo is linked to the old one and, if it scores better, the app offers to replace the old one in one tap.

**Why this priority**: Better input photos are the cheapest quality lever for every later output and a demo highlight ("1 blurry shot flagged with a Bahasa retake tip").

**Independent Test**: Upload a known blurry photo, a dark photo, a low-resolution photo and a well-lit sharp photo; verify bands and tips, then retake the blurry one and accept the replacement.

**Acceptance Scenarios**:

1. **Given** a processed blurry photo, **When** the user opens it, **Then** it shows the band "Perlu foto ulang", the sub-scores and at least one tip about sharpness, all in the active language.
2. **Given** a well-lit, sharp, well-framed product photo, **When** processed, **Then** it is banded "Bagus" with no retake tips.
3. **Given** a poor photo, **When** the user taps "Foto ulang" and uploads a new shot, **Then** the new asset is linked as a retake of the old one and, after processing, if its score is higher the user is offered "Ganti foto lama" which removes the old asset only after confirmation.
4. **Given** the library grid, **When** the user filters by "Perlu foto ulang", **Then** only assets in that band are listed, with their top tip visible.

---

### User Story 3 - Products and duplicates sorted automatically, with easy fixes (Priority: P1)

The library groups product and packaging photos of the same item into a product (SKU cluster) named from what the vision model reads (for example "Sambal Bawang 250 g", variant "Level 5"), and groups exact or near-identical shots as duplicates, keeping the best one visible. The seller can view the grid by product, rename a product, move photos between products, merge two products into one, split selected photos into a new product, and mark a hidden duplicate as "bukan duplikat". The seller's corrections are never overwritten by later automatic processing.

**Why this priority**: Clean products are what composition (006) and the brand kit (004) pick from; the demo shows "4 SKUs clustered, 3 duplicates merged".

**Independent Test**: Upload a prepared set with 4 products (several angles each) and 3 duplicate shots; verify the resulting products and duplicate groups, then merge, split and un-duplicate and verify persistence after a new upload.

**Acceptance Scenarios**:

1. **Given** a batch with several angles of 4 different products, **When** ingest completes, **Then** product photos are grouped into products with a suggested name and variant, visible in a "Per produk" view.
2. **Given** a batch containing the same file twice and two near-identical burst shots, **When** ingest completes, **Then** the identical file is stored once (the user sees "sudah ada di pustaka") and the burst shots form a duplicate group where the higher-quality shot is primary and the other is hidden behind a duplicate badge, and nothing is deleted.
3. **Given** two products that are really one item, **When** the user merges them, **Then** all their assets belong to the chosen product, the other product disappears, and the change is recorded.
4. **Given** a product that mixes two items, **When** the user selects some photos and splits them, **Then** a new product with those photos is created and named from their descriptions (editable).
5. **Given** a hidden duplicate, **When** the user marks it "bukan duplikat", **Then** it becomes a normal visible asset and is never regrouped with that primary again.
6. **Given** user-edited names, categories and product memberships, **When** new photos are ingested or an asset is re-ingested, **Then** the user edits are preserved and new photos may join existing products.

---

### User Story 4 - Product cutouts ready for composition (Priority: P2)

For every product and packaging photo, the library produces a cutout (the product's original pixels on a transparent background) and shows it next to the photo in the detail view with a status: ready, needs review (for example the product touches the frame edge, several separate objects, or a very small product), or failed. Cutouts are what later features paste back into generated scenes, so product pixels always come from the seller's own photo.

**Why this priority**: Real-product fidelity (constitution IV) depends on cutouts, but composition itself ships in a later feature, so the library can launch first without it being visible to users.

**Independent Test**: Upload product photos on plain and busy backgrounds; verify each gets a cutout with a status and that cutouts are stored per tenant and viewable in the detail screen.

**Acceptance Scenarios**:

1. **Given** a product photo on a plain background, **When** ingest completes, **Then** a cutout with status ready is stored and shown on a checkerboard preview in the detail view.
2. **Given** a product photo where the product is cut off by the frame or covers under 5% or over 90% of the image, **When** ingest completes, **Then** the cutout is marked needs review with the reason, and the quality framing sub-score reflects it.
3. **Given** a logo, store, staff or prop photo, **When** ingest completes, **Then** no product cutout is produced (logo cleanup belongs to the brand kit feature).
4. **Given** the user recategorizes a store photo as a product, **When** they save, **Then** a cutout is produced for it by a follow-up processing run.

---

### User Story 5 - People photos with consent (Priority: P2)

When a photo shows people (staff, the owner, customers), the library marks it and asks for consent: the detail view shows "Ada orang di foto ini. Apakah mereka setuju fotonya dipakai untuk promosi?" with "Ya, sudah setuju" and "Tidak". Until consent is granted, the photo is kept in the library but never offered as a reference for composition or in find-similar results used for composition. The library never tries to identify who a person is.

**Why this priority**: UU PDP and the PDP-01 rule require consent for real people; it is a blocker for composition features but not for organizing photos.

**Independent Test**: Upload a staff photo; verify it is flagged with consent unknown and excluded from composition-eligible results; grant consent and verify it becomes eligible; decline and verify exclusion stays.

**Acceptance Scenarios**:

1. **Given** a photo with two people, **When** ingest completes, **Then** the asset shows a people badge with count and consent status `unknown`, and the description contains no names or identifying details.
2. **Given** a people asset with consent `unknown` or `declined`, **When** any composition-eligible query or find-similar for composition runs, **Then** the asset is excluded.
3. **Given** a people asset, **When** the owner taps "Ya, sudah setuju", **Then** consent becomes `granted` with who and when recorded in the asset and the audit log, and the asset becomes eligible.
4. **Given** the upload screen, **When** the user uploads, **Then** a short notice states that photos are processed by AI services outside Indonesia and that photos of people need their consent, with a link to the full notice.

---

### User Story 6 - Browse, search, edit tags and delete (Priority: P2)

The seller browses the library as a grid by category or by product, filters (category, product, quality band, has cutout, people or consent status, duplicates shown or hidden) and searches in plain Bahasa ("keripik pedas kemasan merah") with results ranked by meaning, not only exact words. The detail view shows the photo, cutout, description, detected text on the packaging, colors, scores, tips and tags; the seller can edit category, product name, variant and free tags, and delete the asset. Deleting removes every stored copy.

**Why this priority**: Makes the library usable day to day and lets sellers correct the AI, which keeps later outputs accurate.

**Independent Test**: With a processed library, search in Bahasa, apply filters, edit an asset's category and name, verify search reflects the edit, then delete an asset and verify it disappears everywhere and its files are gone.

**Acceptance Scenarios**:

1. **Given** a processed library, **When** the user searches "sambal botol merah", **Then** matching assets are returned ranked by relevance within 2 seconds, only from the active tenant.
2. **Given** an asset detail, **When** the user changes the category from "Properti" to "Produk" and saves, **Then** the grid, filters and search reflect the new category within a few seconds and the field is marked as user-edited.
3. **Given** an asset, **When** the owner deletes it and confirms, **Then** it disappears from grid, search and find-similar, all its stored files are removed within 1 minute, and a tombstone plus an audit entry remain.
4. **Given** a demo session, **When** it tries to delete an asset, **Then** the delete is refused with the demo read-only message and nothing changes.
5. **Given** a large library, **When** the user scrolls the grid, **Then** assets load page by page without loading full-size images.

---

### User Story 7 - Find similar ("Mirip ini") (Priority: P2)

From any asset the user taps "Mirip ini" and sees up to 12 assets from their own library that look or read most alike (same product from other angles, similar scenes, similar props), each with a similarity cue. This helps pick references and spot near-duplicates, and it is the in-app counterpart of the later `find_similar_assets` tool.

**Why this priority**: A visible multimodal retrieval moment for judges and the retrieval primitive that composition and the later MCP tool reuse.

**Independent Test**: For a product photo with other angles of the same product in the library, open "Mirip ini" and verify same-product assets rank in the top 5, results come only from the active tenant, and hidden duplicates, quarantined and deleted assets never appear.

**Acceptance Scenarios**:

1. **Given** a product asset with 3 other photos of the same product, **When** the user opens "Mirip ini", **Then** at least one of them is in the top 5 and results appear within 3 seconds.
2. **Given** an asset whose visual fingerprint is missing (for example the image similarity service failed during ingest), **When** the user opens "Mirip ini", **Then** results fall back to description-based similarity and the screen still works.
3. **Given** tenant A and tenant B both have similar photos, **When** a tenant A user opens "Mirip ini", **Then** no tenant B asset is ever returned.

---

### User Story 8 - Enterprise console library for campaign assets (Priority: P3)

A bank Marketing or Designer member uses the same library in the desktop console to upload past campaign visuals, product photos, branch photos and people photos for campaigns, with the same categorization, quality, duplicates, products (used as product lines), cutouts, consent, search and find similar. Compliance and Admin members can browse and search but not change the library.

**Why this priority**: One engine, two tiers; the enterprise library matters for style references later but the UMKM flow is the hero.

**Independent Test**: Sign in as the demo enterprise tenant, upload a few campaign visuals from the desktop console, verify ingest and the grid, and verify role restrictions for a Compliance-only member.

**Acceptance Scenarios**:

1. **Given** an enterprise Marketing member in the console, **When** they drag and drop 10 files, **Then** ingest runs with the same live progress and results as the seller app, and past campaign visuals are categorized as campaign visuals.
2. **Given** an enterprise Compliance-only member, **When** they open the library, **Then** they can browse, search and use "Mirip ini", but upload, edit, merge, split, consent and delete controls are absent and the service refuses those actions with a role error.
3. **Given** enterprise and UMKM tenants, **When** the same library screens are used, **Then** behavior differs only through configuration (caps, labels, allowed roles), not separate code paths.

### Edge Cases

- Upload interrupted mid-batch: files fully received are ingested; partially received files are discarded; the user can retry the rest without creating duplicates of received files (duplicate detection by content hash).
- The same photo (identical bytes) uploaded again later: it is not transferred or stored again; the user is pointed to the existing asset. A re-encoded or slightly different copy is processed and grouped as a near-duplicate.
- A batch of only a logo, or 1 to 2 photos: accepted (the 3 to 20 guidance is advice, not a minimum).
- More than 30 files selected: the app keeps the first 30 and tells the user to upload the rest in another batch.
- Vision model rate limited or unavailable: the pipeline retries with backoff, then falls back to the fallback deployment; if both fail, the asset ends `failed` with a retry action; other assets continue.
- Image similarity service (East US) unavailable: the asset is processed without the image fingerprint (duplicates by content hash and perceptual hash only; find similar falls back to descriptions) and a background retry fills it later.
- Search index unavailable: the asset is stored and visible from the primary record (grid still works); search and find similar show a temporary unavailable message; a reconcile job re-pushes missing entries.
- Api restart during ingest: the run fails with the platform restart code (001), processed assets keep their results, unprocessed assets show `failed` with "Proses ulang".
- Two users (enterprise) edit the same asset concurrently: the second save is refused with a "data sudah berubah, muat ulang" conflict message.
- Merge where one product was user-named and one AI-named: the target's name wins; user-edited flags are preserved.
- Photo with prominent text (menu board, banner): the text is captured in the description and marked; categorized as menu or background as appropriate.
- Photos containing customer data (phone numbers, addresses, faces of customers): people consent applies; detected phone numbers or addresses in text are not copied into the search entry.
- Transparent PNG logo: kept with transparency in the working copy; thumbnail rendered on a checkerboard.
- Very large panorama or tiny image (under 300 px short side): accepted, the resolution sub-score and a tip explain the issue.
- Session tenant switched during an upload: the upload continues for the tenant it started under; the new tenant's library does not show it.
- Tenant suspended: library reads and writes are refused per 001.

## Requirements *(mandatory)*

### Functional Requirements

**Upload and storage**

- **FR-001**: The seller app MUST offer "Ambil foto" (camera) and "Pilih dari galeri" (multi-select) plus a dedicated logo slot; the console MUST offer drag-and-drop and a file picker. Both MUST accept JPEG, PNG, WebP and HEIC/HEIF.
- **FR-002**: The client MUST downscale images it can decode to at most 2048 px on the long edge and re-encode photos as JPEG before sending (PNG kept for images with transparency); formats the browser cannot decode (typically HEIC outside Safari) are sent as received and normalized server-side. Files over 25 MB before downscale or of unsupported type MUST be rejected per file with a localized message.
- **FR-003**: A batch MUST contain 1 to 30 files; the service MUST enforce the batch size, per-file size (at most 10 MB as sent) and the tier caps from FR-005 again server-side, refusing before any file bytes are transferred (the batch is declared first with file names, sizes, types and content hashes, then files are sent one by one).
- **FR-004**: Uploads MUST reach the business service only through the web tier (never directly to storage) and MUST show per-file progress; a failed file transfer MUST retry automatically up to 3 times and then offer manual retry, and leaving the upload screen with transfers pending MUST ask for confirmation; the tenant MUST come only from the session (constitution I, II).
- **FR-005**: Per-tier caps MUST be configuration data: UMKM at most 300 active assets and 150 ingested files per rolling 30 days; enterprise at most 5000 active assets and 2000 per rolling 30 days. Exceeding a cap MUST return a specific error with the limit and current usage.
- **FR-006**: Accepted files MUST be stored as the original (as received), a normalized working copy (orientation applied, HEIC converted, GPS and camera serial metadata removed, max 2048 px) and a thumbnail (512 px long edge), all under the tenant's storage location in Indonesia Central using the 001 path rules: containers `originals` (original) and `library` (working copy, thumbnail). The original MUST also have location metadata removed before storage.
- **FR-007**: Each accepted file MUST create a library asset record immediately with status `uploaded`, the content hash of the received bytes, file name, uploader and batch, then start one ingest run for the batch through the shared run lifecycle (admission, fair queue, progress events, terminal event); the upload response MUST return the run id and asset ids.
- **FR-008**: Ingest MUST cost 0 credits; the run MUST still record actual model and service usage (calls, tokens, images) on the run and in telemetry.

**Ingest pipeline**

- **FR-009**: Ingest MUST process each asset in this order: normalize, safety screen, fingerprint and code metrics (content hash, perceptual hash, blur, exposure, resolution, dominant colors), vision verbalization and categorization, image embedding, text embedding, cutout (product and packaging only), quality score finalization (framing uses the cutout when present), duplicate check; then batch-level product grouping and search indexing. Deterministic code steps run before model calls (constitution V spirit).
- **FR-010**: Each asset MUST emit a progress event when it reaches a terminal ingest state (`ready`, `needs_review`, `duplicate`, `quarantined`, `failed`) carrying the asset id, status, category, quality band and product or duplicate reference, without tenant id or binary content; batch-level steps MUST emit progress events with a percentage.
- **FR-011**: Assets MUST be processed with bounded parallelism per run and per service so a 20-photo batch completes within SC-001 without exceeding model rate limits; model calls MUST retry with backoff on throttling and fall back from `chat` to `chat-fallback`.
- **FR-012**: The safety screen MUST analyze every image before any other model call: severity 0 passes, severity 2 flags the asset `needs_review` (usable only after the user confirms), severity 4 or above quarantines it (no thumbnail shown, not indexed, not usable, original kept only until the user deletes it or 30 days pass). Quarantine MUST be recorded in the audit log.
- **FR-013**: Verbalization MUST use the `chat` deployment (`gpt-6-luna`, effort `xhigh`) with a strict structured output following the 08 section 2.1 tag schema: category, product name guess, variant, scene, props, people count, has text, text read from the image (label, menu), caption in Bahasa Indonesia and English, framing assessment and suggested retake tip ids. Images sent to the model MUST be downscaled to at most 1536 px. Descriptions MUST NOT identify people or include names, phone numbers or addresses of individuals.
- **FR-014**: Categories MUST be a fixed, versioned list shared by both tiers: `product`, `packaging`, `logo`, `store_front`, `store_interior`, `staff`, `owner`, `prop`, `background`, `lifestyle`, `menu`, `campaign_visual`, `other`, each with localized labels. Assets uploaded through the logo slot MUST be categorized `logo` unless the user changes it.
- **FR-015**: Quality MUST be a 0 to 100 score combining code metrics for blur (sharpness), exposure (light) and resolution with a framing score (subject fill and cut-off from segmentation and the vision assessment), with bands `good` (70 to 100), `fair` (50 to 69) and `poor` (0 to 49); thresholds and weights MUST be configuration data calibrated on the demo photo set.
- **FR-016**: Assets banded `fair` or `poor` MUST carry one to three retake tip ids from a versioned tip catalog (at minimum: blur, too dark, overexposed or backlit, low resolution, product cut off, product too small, cluttered background, tilted, glare or reflection, text unreadable); tip text MUST live in the i18n message files in Bahasa Indonesia and English.
- **FR-017**: Dominant colors (up to 5 hex values with proportions) MUST be computed in code over the image (and over the cutout when present), never invented by a model, so the brand kit feature can reuse them.
- **FR-018**: An image embedding (Azure Vision multimodal embeddings 4.0, East US) and a text embedding of the verbalization plus tags (`embed`, `text-embedding-3-large`) MUST be computed per usable asset; if the image embedding fails, ingest MUST continue without it and schedule a retry.
- **FR-019**: Duplicate detection MUST group an asset with an existing primary when the content hash matches, or when the perceptual hash distance and image embedding similarity are both within configured near-duplicate thresholds; the highest-quality member MUST become primary (ties: earliest). Grouping MUST be reversible and MUST never delete files.
- **FR-020**: A file whose declared content hash matches an existing non-deleted asset of the tenant MUST NOT be transferred again; no new asset is created, no model call is made, and the user sees "sudah ada di pustaka" linking to the existing asset. Content-hash matches inside the same batch are handled the same way.
- **FR-021**: Product and packaging assets MUST be segmented on CPU inside the business service with an open-source segmenter (BiRefNet or ISNet via rembg); the cutout MUST contain only original pixels plus an alpha channel, be stored as PNG in the `cutouts` container under the tenant path, and record the foreground ratio, bounding box, segmenter model and a status `ready`, `needs_review` (with reason: foreground under 5% or over 90%, multiple dominant components, touches frame edge, holes) or `failed`.
- **FR-022**: Product grouping MUST assign each product or packaging asset to an existing or new SKU cluster using image embedding similarity together with the verbalized product name and variant, within configured thresholds; clusters MUST get a suggested name and variant labels from the verbalizations and a cover asset (highest quality member).
- **FR-023**: User edits (category, product name, variant, tags, cluster membership, "not a duplicate", consent) MUST be recorded as user-owned and MUST NOT be overwritten by later automatic processing; automatic grouping MAY add new assets to user-edited clusters.
- **FR-024**: A failed asset MUST offer "Proses ulang", which starts a new ingest run for that asset only; re-ingest of a `ready` asset MUST be possible after recategorization (for example to produce a cutout).

**Search index**

- **FR-025**: Every usable asset (not quarantined, not deleted, not a hidden duplicate) MUST be pushed to the shared search index `assets-idx` as a document of kind `library` with: asset id, tenant id, category, SKU cluster id, product name, variant, captions (ID and EN), text read from the image, tags, dominant colors, quality score and band, people count and consent status, cutout status, primary flag, created time, the 3072-dimension text vector and the 1024-dimension image vector. The index MUST NOT contain image bytes, storage paths, links, uploader identity or personal data.
- **FR-026**: The index definition MUST be extended additively (new fields only) on top of the definition provisioned by 002 so no index recreate is required; the extension MUST be applied by the post-provision extension point.
- **FR-027**: Every search, filter and similarity query MUST have the tenant filter injected by the business service from the session tenant; no public operation may accept a tenant parameter, and the query builder MUST refuse to run without a tenant filter.
- **FR-028**: Text search MUST be hybrid (keyword plus text vector) with the semantic ranker, over the active tenant's usable assets, supporting the filters in FR-032, and return results within 2 seconds for 95% of queries.
- **FR-029**: The primary record store MUST be the source of truth; index updates MUST follow record changes (edit, merge, split, consent, delete) within 10 seconds; a reconcile operation MUST rebuild or repair a tenant's index entries from the primary records.

**Library UI and operations**

- **FR-030**: The seller app MUST provide a mobile-first library screen reachable from the bottom navigation, and the console a desktop library page, both following Fluent 2 pure-flat design and the anti AI-slop UI rules, with all copy in i18n message files (Bahasa default, English toggle), light and dark themes, WCAG 2.1 AA (keyboard operable in the console, visible focus, touch targets at least 44 px, thumbnails with alternative text from the caption, status never conveyed by color alone).
- **FR-031**: The library MUST show a paged grid (thumbnails only) grouped by category or by product, with counts per group, badges for quality band, duplicates, people and consent, cutout status and processing state, and an empty state that explains what to upload (with an example using real phone photos, not illustrations) and a single upload action.
- **FR-032**: Filters MUST include category, product, quality band, cutout status, people present, consent status, processing status, and show or hide duplicates; filters and text search MUST combine.
- **FR-033**: The asset detail MUST show the working image, cutout preview (checkerboard), captions, text read from the image, dominant colors, quality sub-scores, retake tips with a "Foto ulang" action, product membership, duplicates, people and consent, tags, source, and processing history, and MUST let authorized users edit category, product name, variant and tags.
- **FR-034**: Product operations MUST include rename, move asset to product, merge products (choose target), split selected assets into a new product, and set cover; each MUST update records and index consistently and write an audit entry.
- **FR-035**: Duplicate operations MUST include viewing the group, choosing a different primary, and "bukan duplikat" (split out and never regroup with that primary).
- **FR-036**: Retake MUST open the camera or picker for one photo linked to the original asset; after ingest, if the new score is higher, the user MUST be offered to replace (delete) the old asset with confirmation.
- **FR-037**: Delete MUST, after confirmation, remove the original, working copy, thumbnail and cutout files and the index entry within 1 minute, keep a tombstone (id, content hash, category, deleted by, deleted at) and write an audit entry; deleting a product's last asset MUST delete the empty product.
- **FR-038**: Images MUST be displayed only through short-lived per-file read links issued by the business service after a tenant check (at most 15 minutes, 001 rules); links MUST never be stored in the index or returned for quarantined assets.
- **FR-039**: Concurrent edits MUST be protected with optimistic concurrency; a stale write MUST return a conflict error with a localized reload message.

**People and consent**

- **FR-040**: Assets with people count above 0 MUST get consent status `unknown`; others `not_applicable`. Authorized users MUST be able to set `granted` (with an attestation text) or `declined`; each change MUST record actor and time on the asset and write an audit entry.
- **FR-041**: Assets categorized `staff` or `owner` MUST require a consent decision even if the model counted no people.
- **FR-042**: Composition-eligible queries (the service operation later features and the future MCP tool will call) MUST exclude assets with consent `unknown` or `declined`, quarantined, `needs_review` safety, hidden duplicates and deleted assets.
- **FR-043**: The library MUST NOT perform face recognition, compute face embeddings, or store identity attributes of people.
- **FR-044**: The upload screens MUST show a short notice that photos are processed by AI services outside Indonesia (United States) and that derived descriptions are stored in a search service in Sweden, linking to the full notice from 001; the full notice MUST be extended to name the library processing.

**Find similar**

- **FR-045**: "Mirip ini" MUST return up to 12 usable assets of the active tenant most similar to the chosen asset, using its stored image vector (and the text vector in a hybrid fusion), excluding the asset itself and its duplicates; if the image vector is missing, it MUST fall back to text similarity.
- **FR-046**: The same similarity operation MUST be exposed as an internal service function with a stable signature (asset id or text, category filter, composition-eligible flag, limit) so later features (composition, brand kit, the MCP `find_similar_assets` tool in 011) reuse it without reimplementing tenant filtering.

**Roles, demo, tenancy, audit**

- **FR-047**: Library permissions MUST follow the 001 matrix: all active members can view, search and find similar; upload, re-ingest, edit, product and duplicate operations, consent and delete are allowed for `owner`, `marketing` and `designer`; `admin` and `compliance` are read-only for the library.
- **FR-048**: Demo sessions MUST be allowed to upload, re-ingest, edit tags, set consent, and run product and duplicate operations on the demo tenants (explicit additions to the 001 demo allowlist); delete MUST remain refused with the demo read-only error.
- **FR-049**: Every read and write MUST be tenant-scoped server-side: records by tenant partition, files by tenant path or container, index queries by injected tenant filter, read links per file after a tenant check. Accessing another tenant's asset or product MUST return not found (no disclosure).
- **FR-050**: The feature MUST ship cross-tenant negative tests proving tenant A cannot list, get, search, find similar, obtain read links for, edit, merge into, split, set consent on, re-ingest or delete tenant B assets or products, and that index queries always carry the tenant filter.
- **FR-051**: Audit entries MUST be written for asset deletion, consent changes, quarantine, product merge and split, and duplicate overrides, using the 001 audit entry shape.
- **FR-052**: Ingest runs and library operations MUST emit telemetry spans with `jagarupa.*` attributes (tenant, tier, run, assets count, per-step latency, model deployment, usage) per constitution X.

**Contract**

- **FR-053**: The LibraryAsset record MUST be frozen as a versioned JSON Schema (flat, no `anyOf`/`oneOf`/`allOf`) before implementation and validated by contract tests, including: ids, category, cluster, captions, text read, tags, dominant colors, quality with sub-scores and tip ids, fingerprints, duplicate info, people and consent, cutout info with file reference, safety result, file references, lineage (batch, run, uploader, retake of), user-edited fields, model and segmenter versions, timestamps and status. Later changes MUST be additive within version 1.
- **FR-054**: The library api surface (upload, list, get, update, delete, re-ingest, products, duplicates, consent, search, find similar, read links) MUST be added to the OpenAPI contract, and the new progress event type MUST be added to the run event schema additively with an example; both MUST pass the 001 contract tests.
- **FR-055**: A seed step MUST load a fictional, consented starter library (about 20 photos plus a logo for `t-umkm-busari`, about 10 campaign visuals for `t-bank-nusantara-prima`) through the normal ingest path, idempotently (skip when the tenant already has seeded assets).

### Key Entities

- **LibraryAsset**: one uploaded image in a tenant library. Identity, tenant, status, category (with source AI or user), product cluster, captions (ID, EN), text read from the image, tags, scene, props, dominant colors, quality (score, band, sub-scores, retake tip ids), fingerprints (content hash, perceptual hash), duplicate info (group, primary, overrides), people (count, consent status, actor, time), cutout (status, reason, ratio, box, file, model), safety result, file references (original, working, thumbnail), lineage (batch, run, uploader, retake of, source upload or seed), user-edited fields, model versions, timestamps, tombstone fields when deleted.
- **SkuCluster (Produk)**: a tenant's product grouping: name, variant labels, cover asset, source (AI or user), user-edited flag, member count, timestamps. Membership is held on each asset.
- **Ingest run**: a run of kind `library_ingest` from the 001 lifecycle with input asset ids and batch id; emits per-asset and batch progress events; records usage; costs 0 credits.
- **Retake tip**: catalog entry with stable id, trigger (which sub-score), severity and localized text keys.
- **Library search document**: derived, tenant-filtered entry in `assets-idx` with descriptive fields, filters and vectors; no pixels, paths or personal data.
- **Tier library limits**: configuration per tier: batch size, file size, active asset cap, rolling 30-day ingest cap, parallelism.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a batch of 20 phone photos plus a logo on a 4G-class connection, the first processed card appears within 30 seconds of upload completion and all assets reach a terminal state within 2 minutes, in at least 9 of 10 trial batches.
- **SC-002**: A seller starts an upload from the library screen in at most 3 taps, and 4 of 5 test users (non-technical) complete "upload 10 photos and find the blurry one" without help.
- **SC-003**: Category accuracy is at least 90% on the labeled demo set (at least 60 photos across all categories), measured against human labels.
- **SC-004**: Identical files are never stored twice (100%); near-identical shots are grouped with at least 90% recall and at most 5% false groupings on the demo set.
- **SC-005**: Product grouping places at least 85% of product and packaging photos in the correct product on the 4-product demo set.
- **SC-006**: At least 90% of deliberately blurry or dark photos are banded "Perlu foto ulang" with a relevant tip, and at most 10% of good photos are banded poor.
- **SC-007**: At least 80% of product photos on plain or moderately busy backgrounds get a cutout with status ready that a reviewer judges usable.
- **SC-008**: "Mirip ini" and text search return within 3 seconds and 2 seconds respectively for 95% of requests, and for at least 80% of product queries a same-product asset appears in the top 5.
- **SC-009**: The cross-tenant negative suite passes 100% (zero leaks) on every pull request and against `dev`.
- **SC-010**: Zero assets with consent `unknown` or `declined` are returned by composition-eligible queries in the test suite.
- **SC-011**: After delete, no stored file or search entry of the asset remains after 1 minute.
- **SC-012**: Model and service cost per ingested photo stays at or below about USD 0.01 on average for the demo batch (estimate, measured from recorded usage).

## Assumptions

- 001 and 002 are implemented as specified: session-only tenancy, run lifecycle with the `events` store and resumable stream, credits (0-credit kinds allowed), fair queue, the storage path helper and read links, audit entries, i18n, the two surfaces; `dev` has the `originals`, `library`, `cutouts` containers, the `assets` data container (partition `/tenantId`, `/id`), `assets-idx` with filterable `tenantId`, text vector 3072 and image vector 1024 and semantic configuration `sem`, the Vision resource in East US, and `chat`, `chat-fallback`, `embed` deployments with the app identity roles.
- The index field for the tenant is named `tenantId` (as provisioned by 002 and in 00-conventions); "tenant_id filter" in the research means the same field.
- The shared index `assets-idx` will later also hold approved final assets (006); library documents are distinguished by a kind field.
- Segmentation runs on the single api replica's CPU (1 vCPU, 2 GiB); estimated 1 to 3 seconds per image; if measured latency breaks SC-001, parallelism is tuned or the lighter model is used (a separate segmenter container is a pilot option).
- Enterprise "SKU cluster" is shown as "Produk / lini produk"; the same grouping logic applies.
- Thresholds (quality bands, duplicate and cluster similarity, cutout checks) start from doc 19 and 20 values and are calibrated on the demo set on day 1.
- Demo photos are fictional or consented; no customer data in demo tenants.
- Library assets are retained until the user deletes them; tenant offboarding and bulk export are out of scope (a later feature defines them).
- The 3 to 20 photo range is guidance for the onboarding flow; the brand kit feature (004) decides how many library assets it needs.

## Out of Scope

- Brand kit synthesis, palette naming, logo cleanup and variants (004).
- The MCP server and `find_similar_assets` tool (011); this feature provides the internal service function it will call.
- Composition, composite-back, fidelity checks against generated images and style references in generation (006 and later).
- Query by uploaded image (mood board search), marketplace category taxonomy and listing titles (08 idea 4).
- WhatsApp intake, bulk import from cloud drives, video assets.
- Face recognition, face blurring, and per-person consent forms or signatures (consent is a seller attestation per asset).
- Approved final assets in the index (006) and their approval workflow.

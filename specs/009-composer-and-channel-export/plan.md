# Implementation Plan: Composer and Channel Export

**Branch**: `009-composer-and-channel-export` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/009-composer-and-channel-export/spec.md`

## Summary

Implement the Composer and the channel output contract as two api slices registered through the 006 hook registry. The `channels` slice extends the 006 `config/channel_packs.yaml` into the full, versioned catalog (doc 09 placements plus brand book enterprise formats, pack groups resolving the 004 `channel/*` references, CH-001 to CH-027 metadata, open verification items), validated by the frozen `channel-pack-catalog.v1` schema, and provides the `ChannelPackProvider` for 008 `RulesHook.channel_checks` (code evaluators for CH checks, vision parts handed to the 007 judge) plus the `validate_channel_spec` service (`POST /api/v1/channel-packs/validate`, schema mirrored for the 011 MCP tool). The `composer` slice implements `ComposerHook.compose`: plan per channel (generate: crop from 006 masters with at most 1.25x upscale; `cutout_on_white`: Mode A packshot from the 003 cutout, no model call; `real_photo_only`: crop and light correction of the real photo), apply `post` fixes from a data catalog, grade the photo layer (004 LUT recipe compiled to a 3D LUT, vignette, one sharpen, seeded grain after resize), typeset exact text from approved copy, brief fields and 008 disclaimers and directives with the brand OFL fonts on data-driven layout templates inside the effective safe zone, measure WCAG contrast on real pixels and remediate with palette pairs and flat plates, place the logo, halal mark (official file, valid certificate only) and co-brand partner mark, encode sRGB JPEG with a quality search under the pack cap, write provenance XMP (IPTC `DigitalSourceType`, lineage reference) while no personal EXIF survives, read metadata back, run one Content Safety analysis per asset, pre-flight code CH checks, and hand `composed-asset-input.v1` records to the 007 final gate, with one re-compose cycle for post findings. Web: a listing pack view on both surfaces (preview per channel, flat safe-zone and platform crop outlines, file facts and check status, captions, advice labels, upload guidance), download and ZIP through 15-minute per-blob read links and share to WhatsApp via the Web Share API with files or a `wa.me` fallback, locked until the 010 approval status is `approved`. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; YAML 1.2 for the catalog and Composer configuration.

**Primary Dependencies**: Api: existing Pillow (with `ImageCms`), NumPy, `opencv-python-headless` (007: QR and barcode detectors, saliency, Laplacian), `scikit-image` (007: SSIM for CH-020), `httpx` (Vision Read for the validation service), `azure-ai-contentsafety`, `azure-storage-blob`, `azure-cosmos`, `pydantic` v2, `pyyaml`, `jsonschema`, `azure-monitor-opentelemetry`, FastAPI; new small dependency `defusedxml` (Pillow XMP read-back). Stdlib `zipfile`, `hashlib`. Fonts: the 004 vendored OFL files in `services/api/assets/fonts/`. Web: existing `next-intl`, Radix/shadcn (`Tabs`, `Switch`, `Dialog`, `Sheet`, `Tooltip`, `Badge`), `components/ui/*`; no new web dependency (Web Share API is native).

**Storage**: Cosmos `jr/runs` (HPK `/tenantId,/id`): new doc types `composed_asset` (id `ca-<ulid>`) and `listing_pack_export` (id `lpx-<runId>`); 006 run doc gains an additive `composer` block (catalog snapshot, post-fix catalog version, recompose count, per-channel status); 006 `campaign_result` fills `composedAssetIds`, `composition`, `missing`. 003 LibraryAsset gains optional `partner` (enterprise). Cosmos `jr/audit`: `listing_pack.*` and `composer.*` entries. Blob via the 001 path helper (`assets` purpose): `runs/<runId>/composed/<channelId>.<ext>`, `runs/<runId>/composed/masters/<masterId>-fix<n>.png` (post-fixed masters), `runs/<runId>/exports/listing-pack-<hash8>.zip`; reads from `raw-generations`, `cutouts`, `library`, `brandkits` and the platform halal mark `assets/platform/marks/halal-bpjph.png` (008). Configuration in `services/api/config/`: `channel_packs.yaml` (extended), `composer_layouts.yaml`, `composer.yaml` (thresholds, minimum sizes, quality search, contrast, upscale cap, halal minimum), `post_fix_ops.yaml`; 007 `guardian_gates.yaml` gains CH entries.

**Testing**: PR (no Azure): pytest contract tests (catalog schema and cross-field lint including 006 seed preservation and `genRequest` limits, i18n keys referenced by packs present in both message files, composed-asset-input v1 validation of Composer fixture outputs, `validate-channel-spec.v1` and MCP schema flat lint, `post-fix-ops.v1`, `composer-layouts.v1`, run-event patch merged and examples valid, OpenAPI snapshot diff), a deterministic Composer golden suite on fixture images (exact sizes, caps, overlay-free packs, safe zones, contrast, metadata read-back, stable pixel hashes), CH evaluator fixtures (one positive and one negative per code check), cross-tenant suite. Real Azure (`dev`): `tests/live/test_composer_live.py` (compose from an existing candidate of the seeded demo run: Content Safety, blob writes, final gate call; no image generation) and the 006 Playwright happy path extended to open the listing pack (still 1 image run, merge and manual only).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Content Safety in `ai-jr-eus2-*` (East US 2); Vision Read in `ai-jr-eus-*` (East US) for the validation service; Blob `stjr*` (Indonesia Central). Mid-range Android Chrome and iOS Safari (seller PWA, share sheet), desktop Chromium and Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: listing pack of up to 8 channels composed in under 20 s p95 after the final image (about 0.6 s CPU per channel plus Content Safety calls in parallel); re-compose of affected assets under 10 s; listing pack view under 1 s; ZIP link under 3 s for 8 files; `validate_channel_spec` under 3 s p95 including OCR.

**Constraints**: browser never calls FastAPI; files reach the browser only through per-blob 15-minute read links (002 CORS `GET, HEAD`); tenant only from `TenantContext`; no pack values, thresholds or layout numbers in code; no image model call in this feature (Mode A, food and re-compose included); exact legal strings never altered; composition deterministic; single api replica (thread pool of 2 for composition); no mock mode; quota-safe CI.

**Scale/Scope**: hackathon: 2 demo tenants plus pilot testers; catalog of 39 packs (33 ids for the 32 doc 09 placements, Tokopedia and TikTok Shop main split, plus 6 enterprise formats) in 7 groups; 27 CH checks; 7 user stories, 63 FRs; screens: listing pack (seller and console), upload guide sheet, share flow, partner asset permission form (console); 6 api operations; 2 event types; 4 configuration files.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Listing pack, links, ZIP, catalog view and partner permission are Server Actions in `lib/actions/listing-pack/` and `lib/actions/library/` via `internalFetch`; no new Route Handler; thin routes in `services/api/app/api/v1/{listing_pack,channel_packs}.py`; files are fetched by the browser only through per-blob read links (same sanctioned pattern as 003); composition runs inside the 006 background job. | Pass |
| II | Tenancy From the Token | No tenant id in requests, events or responses; composed assets, exports and partner metadata in `/tenantId` partitions and tenant blob paths; validation resolves image refs through tenant paths and never stores bytes; partner assets only from the same tenant; cross-tenant negative tests for listing pack, links, ZIP, validation refs and partner assets. | Pass |
| III | Rules as Data, Code Before Models | Channel packs, CH metadata, layouts, thresholds and post-fix mappings are versioned YAML validated by frozen schemas; changing a value needs no code change; unverified packs carry `verified: false` and the advice label; CH checks run in code first and never get overridden by vision; tier differences are data (pack `tiers`, brand layout rules), no tier branches in `app/composer` or `app/channels` (lint). | Pass |
| IV | Real Product Fidelity (Composite-Back) | Mode A uses the real cutout with no model call; food packs use only the real photo with crop and light correction (CH-019); the `repaste_cutout` post fix re-pastes original pixels with color match and shadow; no `input_fidelity`, masks or model transparency are relied on. | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Composer hands `composed-asset-input.v1` to the 007 final gate; CH checks decided in code, vision parts delegated to the 007 judge; `post` fixes never consume a loop; one re-compose cycle; one Content Safety analysis per composed asset with fail-closed handling in 007; export requires human approval (010 status). | Pass |
| VI | Exact Text Is Typeset, Never Generated | All text, prices, registration numbers, disclaimers (LF-xx, UL-01), logo, halal mark and partner mark are rendered in code from exact sources; halal mark only with a valid certificate on the composition date; no OJK or LPS logos; the logo is never sent to a model (no model call at all here). | Pass |
| VII | Anti AI-Slop by Construction | Brand style presets drive the grade (LUT, vignette, sharpen, grain in post, in doc 20 order); flat plates instead of scrims or glows; UI is Fluent 2 pure flat with flat 1 px safe-zone outlines, no gradients, sparkle icons or emoji as icons. | Pass |
| VIII | Channel Packs Are the Output Contract | The 006 catalog becomes the full output contract (size, ratio, caps, formats, overlays, safe zones, text area, prohibited content, verified flag, real-photo-only mode); Composer and `validate_channel_spec` enforce it; CH checks reach the Guardian via the 008 hook; export strips GPS and camera EXIF and keeps AI provenance (IPTC marker in file, C2PA manifest on the linked raw generation). | Pass |
| IX | Model and Cost Ceilings | No text, vision or image model call is added (Content Safety only; Vision Read only for the validation service); Mode A and food outputs cost 0 image credits; no quota impact. | Pass |
| X | Observability and Auditability | `jr.composer.*` and `jr.channels.*` spans with `jagarupa.*` attributes; audit record per composed asset (versions, lineage, fonts, directives, post fixes, contrast, safety, metadata, content hash) and per download or share. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Blob, Cosmos and Content Safety; personal EXIF removed by construction; composed files stay in Indonesia Central; only Content Safety (East US 2) and Vision Read (East US) process pixels, already disclosed; demo policy unchanged (all listing pack operations are reads). | Pass |
| XII | Bahasa First, i18n From Day One | All UI copy, reasons, upload guides, advice labels and CH explanations in `messages/{id,en}.json` or catalog-referenced keys checked in CI; seller listing pack mobile-first (2 taps to share or ZIP), console desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen here: catalog schema, composed-asset record, listing pack view, validation request and response plus MCP tool schema (flat, no `anyOf`), post-fix and layout schemas, event patch, OpenAPI; PR contract tests without Azure; minimal golden and cross-tenant tests; live test and e2e on `dev` only, 1 image run. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, UI copy, file names and captions checked by the em dash grep; captions pass through the 006 copy check. | Pass |

Post-design re-check (after Phase 1): still Pass on all principles; no violation needs justification beyond the notes in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/009-composer-and-channel-export/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1 to R22
├── data-model.md        # Catalog, composed asset, layout, lineage, exports, partner assets
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md) and channel-pack-catalog.md
├── checklists/          # requirements, composer-export-compliance
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/studio/runs/[id]/pack/page.tsx          # "Paket Listing" (mobile)
└── (console)/console/studio/runs/[id]/pack/page.tsx     # listing pack (desktop grid)
app/(console)/console/library/[assetId]/partner/page.tsx # partner brand asset permission form

components/listing-pack/                                  # pack-grid, channel-card, safe-zone-overlay, file-facts,
                                                          # check-status, advice-label (reuse 008), caption-panel,
                                                          # export-bar (download, zip, share), upload-guide-sheet,
                                                          # share-to-whatsapp (Web Share + wa.me fallback), locked-notice
components/campaign/timeline/renderers/                   # + composer-asset-ready, composer-completed
lib/
├── actions/listing-pack/                                 # getListingPack, getAssetLink, getZipLink, getChannelCatalog
├── actions/library/partner.ts                            # setPartnerPermission (enterprise)
├── share/web-share.ts                                    # canShareFiles, shareFiles, waMeFallback (client only)
└── types/listing-pack.ts                                 # generated from contracts
messages/{id,en}.json                                     # listingPack.*, composer.*, channels.* (labels, upload guides,
                                                          # CH explanations), errors.EXPORT_* and COMPOSER_*

contracts/
├── channels/{channel-pack-catalog.v1,channel-check.v1,validate-channel-spec.v1}.schema.json + examples/
├── composer/{composed-asset.v1,post-fix-ops.v1,composer-layouts.v1,listing-pack.v1}.schema.json + examples/
├── mcp/validate_channel_spec.json                        # tool schema for 011 (flat)
├── events/run-event.v1.schema.json                       # + composer.asset_ready, composer.completed
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/listing_pack.py                            # view, asset link, zip link (thin)
│   ├── api/v1/channel_packs.py                           # catalog view, validate (thin)
│   ├── api/v1/library_partner.py                         # partner permission (thin)
│   ├── channels/
│   │   ├── catalog.py                                    # load, validate, snapshot, groups, resolve_group
│   │   ├── models.py                                     # ChannelPack, Catalog, CheckDef, CheckResult
│   │   ├── provider.py                                   # ChannelPackProviderImpl (008 channel_checks, resolve_group)
│   │   ├── validation.py                                 # validate_channel_spec service
│   │   └── checks/{geometry,file,overlays,background,content,text_area,provenance,lineage,crops,listing}.py
│   ├── composer/
│   │   ├── hook_impl.py                                  # ComposerHookImpl (006) registration
│   │   ├── planner.py                                    # per-channel plan, mode, master choice, missing reasons
│   │   ├── crop.py                                       # crop planner (R4), saliency for real photos
│   │   ├── packshot.py                                   # Mode A (R5)
│   │   ├── real_photo.py                                 # orientation, straighten, exposure, white balance
│   │   ├── grade.py                                      # LUT compile/apply, vignette, sharpen, grain (R6)
│   │   ├── postfix.py                                    # post-fix catalog and operations (R17)
│   │   ├── typeset.py                                    # fonts, line breaking, number formats, glyph coverage (R7)
│   │   ├── layout.py                                     # templates, safe zones, text area budget, priorities (R8)
│   │   ├── contrast.py                                   # WCAG measurement and remediation (R9)
│   │   ├── marks.py                                      # logo, halal mark, partner mark, plates (R10, R11)
│   │   ├── encode.py                                     # sRGB, quality search, XMP, read-back (R12, R13)
│   │   ├── safety.py                                     # Content Safety per composed asset (R14)
│   │   ├── cobrand.py                                    # co-brand admission check and template placement (R11)
│   │   ├── handoff.py                                    # composed-asset-input.v1 builder, pre-flight
│   │   ├── export.py                                     # listing pack view, links, ZIP, approval gate (R18, R19)
│   │   ├── repository.py                                 # composed_asset, listing_pack_export docs
│   │   ├── events.py                                     # composer.* events, agent.step phases
│   │   └── telemetry.py                                  # jr.composer.* spans and metrics
│   ├── campaign/hooks/composer.py                        # 006 protocol unchanged; default replaced at startup
│   ├── campaign/hooks/rules.py                           # additive optional `ocr` argument on channel_checks
│   ├── guardian/final_gate.py                            # 007: pass OCR lines to channel_checks (additive)
│   ├── library/partner.py                                # 003 additive partner metadata
│   └── core/errors.py                                    # + 009 error codes
├── assets/marks/                                         # none added (official halal mark lives in Blob, 008)
├── config/{channel_packs,composer_layouts,composer,post_fix_ops}.yaml, guardian_gates.yaml (+ CH entries)
└── tests/{contract,composer,channels,tenancy}/ + tests/live/test_composer_live.py

e2e/studio.spec.ts                                        # + open listing pack, safe-zone toggle, locked export
.agent/docs/{architecture,backend}.md                     # composer and channels slices
docs/deployment/00-conventions.md                         # note: composed and exports paths in `assets`
```

**Structure Decision**: Follow the 001 to 008 vertical slices: `channels` (catalog, provider, validation) and `composer` (hook implementation and export) in the api, registered at startup through the 006 hook registry and the 008 rules hook provider slot, never imported by the workflow directly. Additive changes only to earlier features: 006 run doc `composer` block and result fields, 006 brief `enterprise.partnerId`, 008 `channel_checks(ocr=None)`, 007 final gate passes OCR lines and gains CH entries in `guardian_gates.yaml`, 003 LibraryAsset `partner`. Server Actions in `lib/actions/listing-pack` and `lib/actions/library`, UI in `components/listing-pack`, pages under both surfaces. No Bicep change (containers, CORS, Content Safety and Vision already provisioned by 002).

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Browser downloads composed files and ZIPs directly from Blob through per-blob read links | Web Share with files needs `File` objects in the browser; ZIPs up to about 20 MB should not pass through the web container | Streaming through a BFF Route Handler doubles transfer and memory on the 0.5 vCPU web app; same sanctioned pattern as 003 (constitution II prescribes per-blob short-lived SAS) |
| GET operations with a side effect (ZIP build cached by content hash, audit entry for download and share purposes) | Keeps listing pack export working for demo sessions without widening the central demo mutation allowlist | A POST export endpoint would require a demo allowlist change or block judges from the export demo |
| Catalog bundled in the api image (config YAML) rather than published to a store | 006 seeded this file; one source of truth; data-only edits deploy through CD without code changes | Publishing into the 008 `rules_packs` container would create a second catalog and a new pack kind for sizes and safe zones |

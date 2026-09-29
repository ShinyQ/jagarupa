# Tasks: Composer and Channel Export

**Input**: Design documents from `/specs/009-composer-and-channel-export/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 008 merged (tenancy, roles, audit, error envelope, events and SSE, blob path helper and read links, i18n, demo policy; `dev` Blob containers with CORS, Content Safety and Vision; library cutouts, masks and working copies; resolved Brand with logo variants, palette pairs, fonts and LUT recipes, regulated profile; image provenance and raw generations; Composer hook, masters, copy pack, run and result docs, `channel_packs.yaml` seed; final gate, post routing, `guardian_gates.yaml`; rules hook with required disclaimers, directives, `channel_checks` default and official halal mark).

**Tests**: Mandatory per constitution XIII and II: contract tests (catalog schema and cross-field lint, all 009 schemas and examples, Composer output projections against 007 `composed-asset-input.v1`, merged event, brief and library schemas, OpenAPI snapshot, MCP flat lint, i18n key presence) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: deterministic Composer golden suite and CH evaluator fixtures. Live checks run only against `dev` (manual dispatch) and through the 1-image-run merge e2e. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US7 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration skeletons, error codes and message keys.

- [ ] T001 [P] Copy `channel-pack-catalog.v1`, `channel-check.v1`, `validate-channel-spec.request.v1`, `validate-channel-spec.response.v1` schemas to `contracts/channels/` and `composed-asset.v1`, `post-fix-ops.v1`, `composer-layouts.v1`, `listing-pack.v1` to `contracts/composer/`, with `examples/*.json`, from `specs/009-composer-and-channel-export/contracts/`
- [ ] T002 [P] Copy `contracts/mcp/validate_channel_spec.json` and `examples/composed-asset-input.ig_feed_4x5.json` (to `contracts/guardian/examples/`)
- [ ] T003 [P] Apply `run-event.composer.patch.json` to `contracts/events/run-event.v1.schema.json` (two types, `agent.step` phases) and add `contracts/events/examples/composer.{asset_ready,completed}.json`
- [ ] T004 [P] Apply `campaign-brief.v1.patch.json` (`enterprise.partnerId`) to `contracts/campaign/campaign-brief.v1.schema.json` with example `contracts/campaign/examples/campaign-brief.enterprise-cobrand.json`, and `library-asset.v1.patch.json` (`partner`) to `contracts/library/library-asset.v1.schema.json`
- [ ] T005 [P] Merge `openapi.composer.yaml` into `contracts/openapi/api.snapshot.json`
- [ ] T006 [P] Add 009 error codes (`EXPORT_LOCKED`, `EXPORT_NOTHING_EXPORTABLE`, `CHANNEL_UNKNOWN`, `IMAGE_TOO_LARGE`, `IMAGE_UNREADABLE`, `TIER_NOT_ALLOWED`, `COBRAND_PERMISSION_MISSING`, `SOURCE_ASSET_DELETED`, `COMPOSER_FAILED`) to `services/api/app/core/errors.py` and `errors.*` in `messages/{id,en}.json`
- [ ] T007 [P] Add `defusedxml` to `services/api/pyproject.toml` (uv lock) for XMP read-back
- [ ] T008 [P] Add message skeletons `listingPack.*`, `composer.*`, `channels.label.*`, `channels.upload.*`, `channels.check.*` (Bahasa and English) in `messages/{id,en}.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Catalog, configuration, models, storage and hook registration shared by every story.

**CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T009 Extend `services/api/config/channel_packs.yaml` per `contracts/channel-pack-catalog.md`: keep every 006 seed entry and value, add `catalogVersion`, `defaults`, `groups`, the 39 packs with all added fields, `checks` CH-001 to CH-027 (doc 09 section 9, thresholds, vision instructions, message keys) and `openItems` 1 to 12
- [ ] T010 [P] Create `services/api/config/composer.yaml`, `composer_layouts.yaml` (standard templates per layout class, `bank_footer_strip`, `cobrand`, `outlet_card`) and `post_fix_ops.yaml` (research R17) with `version: 1`
- [ ] T011 [P] Contract test `services/api/tests/contract/test_channel_catalog.py`: schema validation, unique ids and 006 id pattern, 006 seed values unchanged (compared with the 006 seed fixture), `genRequest` multiple of 16 and 655,360 to 8,294,400 px, `generationMode` vs `aiGenerationAllowed`, overlay-free packs with text 0, safe zone inside canvas, each pack in exactly one group, `allowedExceptions` only on `channel/enterprise-social`, every 004 `channel_packs_refs.yaml` group exists, every `labelKey`, `uploadGuideKey` and check key present in both message files, rows equal `contracts/channel-pack-catalog.md`
- [ ] T012 [P] Contract test `services/api/tests/contract/test_composer_contracts.py`: `post_fix_ops.yaml` and `composer_layouts.yaml` validate, every post-fix rule id exists in the rule registry (007 SLP and GRD, 008 packs, CH, CMP), every pack layout class has a `standard` template; all 009 examples validate; merged event, brief and library schemas keep 001 to 008 examples valid; flat lint on all 009 schemas; `scripts/lint-mcp-schemas.mjs` covers `contracts/mcp/validate_channel_spec.json`
- [ ] T013 Implement catalog models and loader in `services/api/app/channels/models.py` and `services/api/app/channels/catalog.py` (load once at startup, immutable, `get(channelId)`, `for_tier`, `group_of`, `resolve_group(ref)`, run snapshot of catalog and group versions)
- [ ] T014 [P] Implement composer models in `services/api/app/composer/models.py` (ComposedAsset, LayoutBox, Lineage, ComposeResult, PostFixOp) matching `composed-asset.v1` and the 007 projection
- [ ] T015 Implement `services/api/app/composer/repository.py` (`composed_asset` and `listing_pack_export` docs in `jr/runs`, tenant-partitioned, etag updates) and the blob path helpers for `runs/<runId>/composed/`, `composed/masters/`, `exports/` via the 001 `blob_paths.resolve`
- [ ] T016 Register `ComposerHookImpl` (skeleton returning an empty result with `composition: pending` until US1) in `services/api/app/composer/hook_impl.py` and `ChannelPackProviderImpl` (skeleton `resolve_group` real, `channel_checks` returning `not_evaluated`) in `services/api/app/channels/provider.py` at api startup via the 006 hook registry and the 008 provider slot
- [ ] T017 Extend 006 run doc with the `composer` block and fill `campaign_result.composedAssetIds`, `composition`, `missing` in `services/api/app/campaign/repository.py` (additive)
- [ ] T018 [P] Implement `services/api/app/composer/events.py` (`composer.asset_ready`, `composer.completed`, `agent.step` phases) and `services/api/app/composer/telemetry.py` (`jr.composer.*` spans with `jagarupa.*` attributes, missing and blocked counters)
- [ ] T019 [P] Add a no-tier-branch lint for `services/api/app/composer/` and `services/api/app/channels/` to the existing lint in `services/api/tests/contract/test_no_tier_branch.py`

**Checkpoint**: Catalog, configuration and hooks load; contract tests green; 008 resolution reports `channel/*` references as resolved.

---

## Phase 3: User Story 1 - Campaign image becomes exact, on-brand social assets with typeset text (Priority: P1) MVP

**Goal**: Generated channels (Instagram feed, WhatsApp Status and others) are cropped from masters, graded, typeset with exact text, logo and halal mark inside safe zones, contrast-checked, encoded with provenance and handed to the final gate.

**Independent Test**: quickstart sections 2 and 4: golden suite plus live composition of `ig_feed_4x5` and `wa_status_9x16` with a final gate verdict other than `not_evaluated`.

- [ ] T020 [P] [US1] Crop planner in `services/api/app/composer/crop.py` (master choice, product box and negative-space containment, 1.25x cap, Lanczos resize, `no_compatible_master`)
- [ ] T021 [P] [US1] Grade pipeline in `services/api/app/composer/grade.py` (LutRecipe to 33-point 3D LUT with cache, vignette, one unsharp mask, seeded luminance grain after resize, preset skips)
- [ ] T022 [P] [US1] Typesetting in `services/api/app/composer/typeset.py` (vendored 004 fonts, BASIC layout, greedy line breaking, size search to role minimum, number and currency formatting for `id` and `en`, emoji stripping, glyph coverage with legal-font fallback and `CMP-TXT-03`)
- [ ] T023 [P] [US1] Contrast in `services/api/app/composer/contrast.py` (WCAG luminance, 5th and 95th percentile background over dilated box, thresholds from `composer.yaml`, remediation order palette pair, flat plate, footer strip, `CMP-CON-01`)
- [ ] T024 [US1] Layout engine in `services/api/app/composer/layout.py` (templates, effective safe zone per side and union for shared vertical files, negative-space bias, 12-column grid, minimum sizes, headline 2 lines and `CMP-TXT-01`, legal fit and `CMP-TXT-02`, text-area budget with drop priorities, skipped elements) (depends on T022, T023)
- [ ] T025 [P] [US1] Marks in `services/api/app/composer/marks.py` (logo variant by background, size range, clear space, busy-background plate, `CMP-LOGO-01`; halal mark from the official platform file with certificate re-check on composition date and `CMP-HAL-01`; registration text and AI label directives; no regulator logos)
- [ ] T026 [P] [US1] Encoding and metadata in `services/api/app/composer/encode.py` (sRGB via ImageCms, JPEG quality search 90 to 60 with 4:2:0 and progressive, PNG when listed, XMP `DigitalSourceType` and lineage reference for generated-derived files, no EXIF copied, read-back with `getxmp` and `getexif`, `CMP-META-01`)
- [ ] T027 [P] [US1] Composed-asset Content Safety in `services/api/app/composer/safety.py` (one analysis per asset, downscaled copy within limits, one retry, omit on failure)
- [ ] T028 [US1] Handoff and pre-flight in `services/api/app/composer/handoff.py` (build `composed-asset-input.v1` with role mapping, required disclaimers with rule ids, layout, logo box, product placement, grade recipe, safety, `postFixesApplied`; pre-flight code CH checks via the provider)
- [ ] T029 [US1] Planner and hook in `services/api/app/composer/planner.py` and `hook_impl.py` (per-channel plan by generation mode, thread pool of 2, record per asset, events, missing reasons, `partial` on hook failure, audit `composer.asset_composed`) (depends on T020 to T028)
- [ ] T030 [US1] 006 workflow `composer` executor wiring in `services/api/app/campaign/executors/composer.py` to pass masters, copy pack, required disclaimers and directives (008 `CopyRules`), brand and post fixes; update `campaign_result` (depends on T029)
- [ ] T031 [P] [US1] Golden fixtures in `services/api/tests/composer/fixtures/` (masters 1088x1920 and 1088x1360, cutout with mask, brand kit with fonts, palette, preset, logo variants, copy pack, disclaimers, halal directive) and golden test `services/api/tests/composer/test_golden_social.py` (exact sizes, caps, safe zones, contrast at least 4.5 for legal, exact strings in layout, grade order, metadata read-back, stable pixel hashes, projection validates against 007 schema)
- [ ] T032 [P] [US1] Overflow and edge fixtures test `services/api/tests/composer/test_text_edges.py` (`CMP-TXT-01`, `CMP-TXT-02`, `CMP-TXT-03`, emoji, ALL CAPS labels, halal expired on composition date)
- [ ] T033 [US1] Timeline renderers `components/campaign/timeline/renderers/composer-asset-ready.tsx` and `composer-completed.tsx` registered in the 006 renderer registry with i18n keys

**Checkpoint**: A campaign produces composed social assets and the final gate evaluates them.

---

## Phase 4: User Story 2 - Marketplace main image in Mode A (Priority: P1)

**Goal**: Marketplace main, variant, catalog and Google packs are the real cutout on white, no model call, no overlays.

**Independent Test**: quickstart section 4 with `shopee_main` and `tokopedia_main` only: 0 image calls, exact size, cap, background band, fill, empty overlay log, SSIM at least 0.95.

- [ ] T034 [P] [US2] Mode A packshot in `services/api/app/composer/packshot.py` (fill target from pack, 1.25x cap and `CH-008` flag, 2% offset, code contact shadow, background per rule, no grade on product pixels)
- [ ] T035 [US2] Planner support for `cutout_on_white` (no candidate needed, skip all overlays with reasons, prices and disclaimers to caption only, `cutout_missing`) in `services/api/app/composer/planner.py`
- [ ] T036 [US2] Confirm 006 admission and render plan skip the image step when every channel is `cutout_on_white` or `real_photo_only` and pass `candidate=None` to the Composer hook in `services/api/app/campaign/plan.py` (additive guard)
- [ ] T037 [P] [US2] Golden test `services/api/tests/composer/test_golden_mode_a.py` (1200x1200 and 1500x1500, caps, background band mean at least 250 and std at most 3, fill range, empty overlay log, no AI marker, SSIM in mask)

**Checkpoint**: Marketplace main images are produced without any image model call.

---

## Phase 5: User Story 3 - Listing pack preview, download, share to WhatsApp and upload guidance (Priority: P1)

**Goal**: Sellers and reviewers preview every channel with safe zones, then download, ZIP or share after approval, with upload guides.

**Independent Test**: quickstart section 5: previews and overlays for every channel; locked before approval; ZIP contents, share sheet on Android, `wa.me` fallback on desktop; 404 for another tenant.

- [ ] T038 [US3] Export service in `services/api/app/composer/export.py` (listing pack view per `listing-pack.v1`, approval gate from the 006 result approval field, exportable and lock reasons, per-blob read links with purposes, ZIP build with stored entries, captions per language with caption-placement disclaimers, `README_upload.txt` from i18n, content-hash reuse, audit entries for download, ZIP and share)
- [ ] T039 [US3] Thin routes in `services/api/app/api/v1/listing_pack.py` (`GET /listing-pack`, `GET /assets/{id}/link`, `GET /zip`) and `services/api/app/api/v1/channel_packs.py` (`GET /channel-packs`) with tenant context and 404 on foreign runs (depends on T038)
- [ ] T040 [P] [US3] Server Actions in `lib/actions/listing-pack/` (`getListingPack`, `getAssetLink`, `getZipLink`, `getChannelCatalog`) via `internalFetch`, types in `lib/types/listing-pack.ts`
- [ ] T041 [P] [US3] Client share helper `lib/share/web-share.ts` (`canShareFiles`, fetch files through read links into `File` objects, `navigator.share({files, text})`, fallback downloads plus `wa.me` link, cancel handling)
- [ ] T042 [US3] Components in `components/listing-pack/` (pack-grid, channel-card with true-aspect preview, file-facts, check-status with advice label reuse from 008, safe-zone-overlay drawing flat 1 px outlines for the effective zone and platform crops, caption-panel, export-bar with locked-notice, upload-guide-sheet, share-to-whatsapp, missing card with retake tip, `ig_feed_3x4` manual-upload option) following Fluent 2 pure flat rules (depends on T040, T041)
- [ ] T043 [US3] Pages `app/(seller)/app/studio/runs/[id]/pack/page.tsx` (mobile-first, 2 taps to share or ZIP) and `app/(console)/console/studio/runs/[id]/pack/page.tsx` (desktop grid, rule ids visible), plus the "Paket Listing" entry from the 006 result view (depends on T042)
- [ ] T044 [P] [US3] Fill `channels.label.*`, `channels.upload.*` (numbered steps per marketplace, catalog and food channel), `listingPack.*` copy and the unverified-spec note in `messages/{id,en}.json`
- [ ] T045 [P] [US3] Api test `services/api/tests/composer/test_export.py` (locked states per approval value and open BLOCKER, ZIP entries and names, captions, hash reuse, audit entries, demo session can read view and links)

**Checkpoint**: The listing pack is usable end to end once approval exists.

---

## Phase 6: User Story 4 - Channel packs as the versioned output contract and CH checks reach the Guardian (Priority: P2)

**Goal**: CH-001 to CH-027 evaluated by the provider for the final gate and the validation service; versions recorded everywhere.

**Independent Test**: quickstart section 3: CH fixtures, validation service responses, final gate with CH gates evaluated.

- [ ] T046 [P] [US4] Code evaluators in `services/api/app/channels/checks/geometry.py` (CH-001, CH-002, CH-027), `file.py` (CH-003, CH-004), `overlays.py` (CH-005 OCR outside mask, CH-006 layer log and border detector, CH-014, CH-015), `background.py` (CH-007, CH-008), `content.py` (CH-010 regex, CH-011 OpenCV QR and barcode, CH-012 and CH-013 lexicons with vision part, CH-017, CH-024 language), `provenance.py` (CH-018), `lineage.py` (CH-019, CH-020 SSIM, CH-021), `crops.py` (CH-016), `listing.py` (CH-025, CH-026 delta E with vision part), plus delegated vision results with instructions (CH-009, CH-022, CH-023)
- [ ] T047 [US4] Provider `channel_checks(ctx, composed, brand, ocr=None)` in `services/api/app/channels/provider.py` (activation from pack fields and `allowedExceptions`, severity overrides, results per `channel-check.v1`, mapping to 008 `ruleResult` and 007 findings, advice flag from `verified`) (depends on T046)
- [ ] T048 [US4] Additive 008 and 007 wiring: optional `ocr` argument in `services/api/app/campaign/hooks/rules.py` and `services/api/app/rules/hook_impl.py`; 007 `services/api/app/guardian/final_gate.py` passes Read OCR lines and forwards delegated CH instructions to its vision judge; CH-001 to CH-027 entries in `services/api/config/guardian_gates.yaml`; CH ids registered as owner 009 in the 008 rule registry
- [ ] T049 [US4] Validation service `services/api/app/channels/validation.py` (image ref through tenant paths or bytes up to 8 MB, never stored, Vision Read when no OCR, lineage checks from `composedAssetId`, summary and counts) and route `POST /api/v1/channel-packs/validate` in `services/api/app/api/v1/channel_packs.py`
- [ ] T050 [P] [US4] CH fixture suite `services/api/tests/channels/test_ch_checks.py` (one positive and one negative per code-decided CH id; results validate against `channel-check.v1`)
- [ ] T051 [P] [US4] Contract test `services/api/tests/contract/test_validate_channel_spec.py` (request and response examples, service outputs validate, MCP tool output fields subset of the response schema)
- [ ] T052 [US4] Version recording: catalog and group versions on run snapshot, composed assets, final gate verdict `packVersions` (007 additive) and audit in `services/api/app/composer/planner.py` and `services/api/app/channels/catalog.py`

**Checkpoint**: CH gates are evaluated at the final gate; the validation service is ready for 011.

---

## Phase 7: User Story 5 - Food delivery placements only improve the seller's real photo (Priority: P2)

**Goal**: Food delivery packs use the real library photo with crop and light correction only.

**Independent Test**: quickstart section 4 with food channels only: 0 image calls, lineage operations limited, caps met, CH-019 and CH-022 results.

- [ ] T053 [P] [US5] Real-photo processing in `services/api/app/composer/real_photo.py` (EXIF orientation, straighten from dominant lines up to 5 degrees, saliency-kept crop to pack ratio, gray-world white balance, exposure to target mean L without clipping over 2%, resize, `source_too_small`, whole-dish check and retake tip)
- [ ] T054 [US5] Planner support for `real_photo_only` (source photo selection from the brief product's library assets, outlet card logo only when food visible, no LUT, grain or vignette, lineage operations list) in `services/api/app/composer/planner.py`
- [ ] T055 [P] [US5] Golden test `services/api/tests/composer/test_golden_food.py` (720x720 at most 300 KB, 1200x900 at most 500 KB, 1000x1000 at most 200 KB, lineage operations only from the allowed list, no AI marker, CH-019 pass, CH-022 flag on the hand fixture)

**Checkpoint**: Food delivery outputs never contain generated pixels.

---

## Phase 8: User Story 6 - Guardian post fixes applied without spending a loop (Priority: P2)

**Goal**: `post` findings in-loop and at the final gate are applied deterministically; one re-compose cycle.

**Independent Test**: quickstart section 2 post-fix fixtures and a live re-compose after a footer finding.

- [ ] T056 [US6] Post-fix engine in `services/api/app/composer/postfix.py` (load `post_fix_ops.yaml`, master-stage ops before crops: `repaste_cutout` with Reinhard transfer, feather and contact shadow, `saturation_pullback`, `regrade`; channel-stage ops: `add_grain`, `reduce_sharpen`, `relayout_footer`, `replace_logo`, `reencode`, `strip_overlays`, `rewhiten_background`, `rescale_product`, `relayout`, `rewrite_metadata`; `CMP-FIX-01` for unmapped ids; post-fixed masters stored under `composed/masters/`)
- [ ] T057 [US6] Re-compose path in `services/api/app/composer/hook_impl.py` for the 007 `composer_recompose` route (only affected assets, attempt 2, unchanged assets kept, snapshotted catalog version, no image call) and the 006 run `recomposeCount`
- [ ] T058 [P] [US6] Test `services/api/tests/composer/test_post_fixes.py` (each op applied and listed, unmapped id reported, re-compose changes only affected assets, pixel hashes of untouched assets unchanged)

**Checkpoint**: Post fixes and the final re-compose work without loops or image calls.

---

## Phase 9: User Story 7 - Bank assets with exact legal footers, logo rules and co-brand layouts (Priority: P2)

**Goal**: Enterprise footer strip with LF strings at brand minimum sizes, logo rules, co-brand with partner assets from the same tenant.

**Independent Test**: quickstart section 6.

- [ ] T059 [US7] Enterprise layout support in `services/api/app/composer/layout.py` and `marks.py` (`bank_footer_strip` template, Inter legal font, per-pack `legalMinPx` and `logoWidthPct`, English supplement after Bahasa, AI label right-aligned, `specimen_on_money` and `no_regulator_logo` pass-through)
- [ ] T060 [US7] Partner assets: `services/api/app/library/partner.py` and thin route `services/api/app/api/v1/library_partner.py` (`PUT` and `DELETE /api/v1/library/assets/{assetId}/partner`, enterprise marketing or admin only, evidence asset in the same tenant, audit `library.partner_permission_set`)
- [ ] T061 [US7] Co-brand admission check (`COBRAND_PERMISSION_MISSING`, `TIER_NOT_ALLOWED`) registered through the 006 admission extension in `services/api/app/composer/cobrand.py` and the `cobrand` template placement (one primary tenant logo, secondary partner mark at 60% height with clear space, "bersama" label, partner product via composite-back)
- [ ] T062 [P] [US7] Console partner permission form `app/(console)/console/library/[assetId]/partner/page.tsx` with Server Action `lib/actions/library/partner.ts` and `messages` keys
- [ ] T063 [P] [US7] Golden test `services/api/tests/composer/test_golden_bank.py` (LF-01 and LF-08 exact strings, Inter at 22, 26 and 18 px minimum, contrast at least 4.5, one bank logo, no regulator logo layer, co-brand marks and refusal without permission, English supplement ordering)

**Checkpoint**: Bank demo formats and co-brand are ready.

---

## Phase 10: Polish and Cross-Cutting Concerns

- [ ] T064 [P] Cross-tenant negative suite `services/api/tests/tenancy/test_composer_tenancy.py` (tenant A gets 404 for tenant B listing pack, asset links, ZIP, composed asset ids and image refs in validation, partner assets and permission changes; co-brand never reads another tenant's assets)
- [ ] T065 [P] Live test `services/api/tests/live/test_composer_live.py` (`-m live`, manual dispatch: compose the seeded candidate for `ig_feed_4x5`, `wa_status_9x16`, `shopee_main`, `gofood_menu`; Content Safety results; final gate CH gates evaluated; 0 image calls in `usage_ledger`; record composition duration from the final image to `composer.completed` over 3 runs and assert the SC-006 targets)
- [ ] T066 Extend `e2e/studio.spec.ts` (merge and manual only, still 1 image run): open the listing pack, toggle the safe-zone overlay, assert the locked export state
- [ ] T067 [P] Update `.agent/docs/architecture.md` and `.agent/docs/backend.md` (composer and channels slices, catalog, hooks, export) and `docs/deployment/00-conventions.md` (composed and exports paths in `assets`)
- [ ] T068 Run the em dash grep over `specs/`, `messages/`, `services/api/config/` and fix hits; run `bun run lint`, `bun run typecheck`, `uv run ruff check app` and the contract suite
- [ ] T069 Validate quickstart sections 1 to 7 on `dev`, measure SC-008 (share of `post` findings resolved in one Composer pass) on the 007 calibration set, and record results in `.agent/memory/` per AGENTS.md

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1): no dependencies.
- Foundational (Phase 2): depends on Setup; blocks all user stories.
- US1 (Phase 3) and US2 (Phase 4): depend on Phase 2; US2 reuses the planner, encoder and handoff from US1 (T026, T028, T029).
- US3 (Phase 5): depends on US1 or US2 for composed assets; approval status comes from 010 (locked until then).
- US4 (Phase 6): depends on Phase 2; T046 and T047 can run in parallel with US1; T048 needs the 007 final gate.
- US5 (Phase 7): depends on US1 planner and encoder.
- US6 (Phase 8): depends on US1.
- US7 (Phase 9): depends on US1; co-brand depends on T060.
- Polish (Phase 10): after the desired stories.

### Parallel Opportunities

- T001 to T008 in parallel.
- T010, T011, T012, T014, T018, T019 in parallel after T009 starts.
- US1: T020, T021, T022, T023, T025, T026, T027 in parallel; then T024, T028, T029, T030.
- US4 evaluators (T046) in parallel with US1 work.
- Web tasks T040, T041, T044 in parallel with api T038.

### Parallel Example: User Story 1

```text
Task: "Crop planner in services/api/app/composer/crop.py"
Task: "Grade pipeline in services/api/app/composer/grade.py"
Task: "Typesetting in services/api/app/composer/typeset.py"
Task: "Contrast in services/api/app/composer/contrast.py"
Task: "Encoding and metadata in services/api/app/composer/encode.py"
```

## Implementation Strategy

### MVP First (User Stories 1 to 3)

1. Phases 1 and 2 (contracts, catalog, hooks).
2. US1 (social assets with exact text) and US2 (Mode A), then US3 (listing pack; export unlocks when 010 lands).
3. Validate quickstart sections 1, 2, 4 and 5; demo.

### Incremental Delivery

1. Add US4 (CH checks and validation service) so the final gate stops reporting CH gates `not_evaluated` and 011 can wrap the tool.
2. Add US5 (food), US6 (post fixes and re-compose), then US7 (bank footer and co-brand; co-brand is the first cut if late, per the synthesis cut order).

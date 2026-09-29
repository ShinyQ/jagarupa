# Tasks: Auto Brand Kit

**Input**: Design documents from `/specs/004-auto-brand-kit/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001, 002 and 003 merged (tenancy, run lifecycle, SSE, credits, `brands` container, `brandkits` Blob container, library records and segmenter).

**Tests**: Mandatory per constitution XIII and II: contract tests (schemas, OpenAPI snapshot, event addition, flat lint, i18n parity) and the cross-tenant negative suite. Other tests are minimal: color math and rubric golden tests only. Live tests and e2e run against `dev` on main and manual dispatch only. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US5 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, infra hooks in `infra/hooks/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies, frozen contracts, configuration and assets.

- [ ] T001 Add `jinja2` to `services/api/pyproject.toml` with `uv add jinja2` and run `uv lock` (rembg, numpy, Pillow already present from 003)
- [ ] T002 [P] Copy frozen contracts into the repo: `contracts/brand/{brand-kit-version.v1,rubric.v1,resolved-brand.v1,photo-analysis.v1,kit-synthesis.v1}.schema.json` and `contracts/brand/examples/{brand-kit-version.umkm,resolved-brand.umkm,rubric.enterprise-fixture}.json` from `specs/004-auto-brand-kit/contracts/`
- [ ] T003 [P] Apply `specs/004-auto-brand-kit/contracts/run-event.brandkit.patch.json` to `contracts/events/run-event.v1.schema.json` (enum entry, one if/then block, `$defs.brandkitSectionReady`) and add `contracts/events/examples/brandkit.section_ready.json`
- [ ] T004 [P] Create configuration in `services/api/config/brand/`: `fonts.yaml`, `style_presets.yaml`, `registers.yaml`, `context_pack.id.yaml` (doc 20 technique 4 settings, props, light, negative list), `category_packs.yaml`, `channel_packs_refs.yaml`, `rubric_templates/umkm-default.v1.yaml`, `rule_ids.yaml`, `banned_phrases.yaml` (doc 20 section 3 lists verbatim), `regulated.yaml`, `tips.yaml`, each with `version: 1`, exactly per `specs/004-auto-brand-kit/contracts/catalogs.md`; extend `services/api/config/tiers.yaml` with `runKindPrices.brand_kit: 0` and per-tier `brandKit` block per data-model.md
- [ ] T005 [P] Vendor the 10 OFL font families: TTF (Latin + Latin Extended subsets) with `OFL.txt` and pinned sha256 into `services/api/assets/fonts/` plus `fonts.yaml`; WOFF2 copies into `public/fonts/` with `OFL.txt`; declarations in `lib/brand/fonts.ts` via `next/font/local`, loaded lazily per family
- [ ] T006 [P] Add i18n keys to `messages/id.json` and `messages/en.json`: `brand.*` (nav "Merek", sections, questions and options, categories, channels, presets labels and descriptions, registers, sapaan, contrast badge, disclosure outside Indonesia, "advice, not legal clearance", attestation `brand.regulated.attest.v1`, reminders, history, rollback, diff markers, empty states), `brandkit.progress.*` (7 steps), `brandkit.tip.*`, warning codes `brand.warning.*`, `errors.BRANDKIT_*`, `errors.REGULATED_*`, `errors.BRAND_KIT_NONE`; Bahasa written natively

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Models, persistence, shared math, rubric instantiation, run kind skeleton, contract and isolation harness. Blocks every user story.

- [ ] T007 [P] Contract test `services/api/tests/contract/test_brand_schemas.py`: all schemas are valid 2020-12; examples validate (`brand-kit-version.umkm`, `resolved-brand.umkm`, UMKM rubric inside it and `rubric.enterprise-fixture` against `rubric.v1`); criteria weights sum to 100 in both rubrics; `photo-analysis.v1` and `kit-synthesis.v1` are strict-mode compatible (every object `additionalProperties: false`, every property listed in `required`); no `anyOf`, `oneOf`, `allOf` anywhere
- [ ] T008 [P] Extend `scripts/lint-mcp-schemas.mjs` to lint `contracts/brand/*.json` and `scripts/check-i18n.mjs` to require `brand.category.*`, `brand.channel.*`, `brand.preset.*`, `brand.register.*`, `brandkit.progress.*`, `brandkit.tip.*`, `brand.warning.*` for every id in `services/api/config/brand/*.yaml` and `errors.<CODE>` for every code in `specs/004-auto-brand-kit/contracts/error-codes.md`
- [ ] T009 [P] Catalog parity test `services/api/tests/contract/test_brand_catalogs.py`: enums for fonts, presets, categories, channels, registers in the schemas equal the ids in `config/brand/*.yaml`; every hard gate id in `rubric_templates/umkm-default.v1.yaml` and `category_packs.yaml` exists in `rule_ids.yaml`; template weights sum to 100
- [ ] T010 Pydantic models in `services/api/app/brand/models.py`: `Brand`, `BrandKitVersion` v1, `Profile`, `LutRecipe`, `RulesPackRef`, `Rubric` v1 (snake_case aliases per section 12), `BrandKitDraft`, `BrandRegulated`, `ResolvedBrand` v1, `PhotoAnalysis` v1, `KitSynthesis` v1, request and view models from `contracts/openapi.brand.yaml`; `to_view()` drops `tenantId` and `files`; round-trip test added to `test_brand_schemas.py`
- [ ] T011 Repository `services/api/app/brand/repository.py` (Cosmos `brands`, every method takes `TenantContext`, partition `/tenantId`,`/id`; get or create brand; create-only version write returning conflict on 409; draft CRUD with `If-Match`; regulated get and replace with `If-Match`; list versions by brand; no cross-partition queries from user paths)
- [ ] T012 [P] Storage `services/api/app/brand/storage.py` (paths via 001 `tenancy.blob_paths.resolve` in container `brandkits` for drafts, versions and regulated; `put`, `copy_prefix` draft to `v<n>/`, `delete_prefix`; `read_links(ctx, blobs)` via 001 `issue_read_sas` 15 min; guard that refuses the `brandbooks` container)
- [ ] T013 [P] Color math `services/api/app/brand/color.py` (sRGB to Lab D65, CIEDE2000, WCAG luminance and contrast, hex helpers) and golden test `services/api/tests/brand/test_color.py` (34 Sharma 2005 CIEDE2000 pairs within 1e-4; WCAG black on white 21.0, `#777777` on white about 4.48)
- [ ] T014 [P] Catalog loader `services/api/app/brand/catalogs.py` (loads and validates `config/brand/*.yaml` at startup, exposes versions for `meta.catalogVersions`, serves `GET /api/v1/brand/catalog` view)
- [ ] T015 Rubric instantiation `services/api/app/brand/rubric.py` (pure function: template + profile + category and channel mapping -> `Rubric` and `RulesPackRef[]`; palette by role keys, forbidden colors, fonts, merged banned groups with severities, category gates with `source: category`, id `umkm-<brandId lowercased>`, version `<n>.0.0`, packs `resolved: false`) and golden test `services/api/tests/brand/test_rubric.py` (food example equals the rubric in `contracts/brand/examples/brand-kit-version.umkm.json`; cosmetics adds `BPOM-COS-01`; output validates `rubric.v1`)
- [ ] T016 [P] Permissions `services/api/app/brand/permissions.py` (`brand.read` all active roles; `brand.write` UMKM owner, enterprise marketing, designer, admin) registered in the 001 permission map; limits `services/api/app/brand/limits.py` (tier `brandKit` config: enabled, 1 active run, runs per 24 h window with reset time, min and max products)
- [ ] T017 [P] Error codes in `services/api/app/core/errors.py` per `specs/004-auto-brand-kit/contracts/error-codes.md`
- [ ] T018 Register run kind `brand_kit` in `services/api/app/runs/kinds/brand_kit.py` (input validation per `BrandKitRunInput`, 0-credit estimate, usage fields per data-model, terminal result `{brandId, draftId}`, failure codes) and extend the 001 `CreateRunRequest.kind` enum; wire an Agent Framework workflow skeleton `services/api/app/brand/pipeline/workflow.py` (prepare, fan-out logo_clean, palette, photo_analyst, fan-in kit_synthesizer, kit_validator, render; executor events mapped to `run.progress` steps `brandkit.*` and `brandkit.section_ready`)
- [ ] T019 [P] Demo policy: add the allowlist entries from research R15 to `lib/demo/demo.config.ts` (`brand_kit` demo run kind, draft PATCH, POST, DELETE, confirm, rollback; `PUT /api/v1/brand/regulated` excluded) and mirror the rule in the api demo guard
- [ ] T020 Cross-tenant harness `services/api/tests/brand/conftest.py` (tenants A and B with seeded library assets and brands, Cosmos and Blob doubles as fixtures only, api client with the 001 caller token fixture; `@pytest.mark.live` variant against `dev` with two pilot test tenants) and suite file `services/api/tests/brand/test_cross_tenant.py` (grown per story)
- [ ] T021 Api routes skeleton `services/api/app/api/v1/brand.py` with every operation in `contracts/openapi.brand.yaml` (thin, calling `BrandService`), router registration, then regenerate `contracts/openapi/api.snapshot.json` with `scripts/export_openapi.py` and make the 001 snapshot test pass
- [ ] T022 [P] Server Action shells `lib/actions/brand/{brand,suggestions,draft,versions,resolved,regulated}.ts` with `internalFetch`, the 001 `ActionResult` envelope and `If-Match` passthrough; types from `openapi-typescript`
- [ ] T023 [P] Telemetry helpers `services/api/app/brand/telemetry.py` (spans `jagarupa.brandkit.*`, attributes tenant, tier, run, kitVersion, stage, deployment, effort, fallbackUsed, tokens incl. reasoning)
- [ ] T024 [P] Seller navigation entry "Merek" in `lib/nav/` and empty route group shell `app/(seller)/app/brand/page.tsx` showing brand status from `getBrand`

**Checkpoint**: contracts frozen and tested, persistence and run kind ready; stories can start.

---

## Phase 3: User Story 1 - Draft kit from logo, product photos and quick questions (Priority: P1) MVP

**Goal**: A UMKM owner starts a kit (or it auto-starts after the first ingest) and watches a complete draft fill the kit card live.

**Independent Test**: Quickstart C: start a kit run with defaults on the demo tenant; a complete, valid draft appears within 2 minutes with live sections and replay after reconnect.

- [ ] T025 [US1] `BrandService.suggest_inputs` in `services/api/app/brand/service.py` per research R2 (eligible logo and products from the 003 repository, one per SKU cluster then by quality, answer pre-fill mapping from library tags, `canStart`, `blockedReason`) wired to `GET /api/v1/brand/kit/suggestions`
- [ ] T026 [US1] Admission rules in `services/api/app/runs/kinds/brand_kit.py`: tier enabled, role, eligibility and tenant ownership of every asset id (other-tenant ids reported as missing), min 3 and max 10 products, `replaceDraft` when a draft exists, 1 active run and 24 h cap (`BRANDKIT_RUN_ACTIVE`, `BRANDKIT_CAP_REACHED` with reset time), free text `targetBuyer` and `toneWords` passed to the 001 G1 hook; set and clear `brand.activeKitRunId`
- [ ] T027 [P] [US1] Pipeline `services/api/app/brand/pipeline/prepare.py` (re-check eligibility at start, load working copies at most 1536 px and cutout alphas from 003 storage, fail `BRANDKIT_INPUT_INELIGIBLE` if fewer than 3 remain)
- [ ] T028 [P] [US1] Logo module `services/api/app/brand/logo.py` and step `pipeline/logo_clean.py` per research R3 (segmenter reuse, component and ratio checks, trim, pad, four variants, quality status and tip ids, wordmark rendering with the headline font when `noLogo`)
- [ ] T029 [P] [US1] Palette module `services/api/app/brand/palette.py` and step `pipeline/palette_step.py` per research R4 (weighted foreground sampling, exclusions, k-means 8, Lab merge below 10, ranking, roles, derived neutrals, degenerate fill, approved pairs, swatch strip image with index labels)
- [ ] T030 [P] [US1] Photo analysis step `services/api/app/brand/pipeline/photo_analyst.py` (prompt in `services/api/app/brand/prompts/photo_analyst.md`, strict `photo-analysis.v1` output, `chat` at `xhigh`, fallback `chat-fallback` at `high` on 429, 5xx or timeout, one repair retry, usage capture); `prohibitedProduct != none` emits `guardrail.blocked` (stage G5, reason `category_prohibited`) and ends the run blocked
- [ ] T031 [US1] Kit synthesis step `services/api/app/brand/pipeline/kit_synthesizer.py` (prompt `prompts/kit_synthesizer.md` with stable cached prefix: catalogs, register rules, context pack, category rules summary; inputs: swatch strip, logo, 2 best product photos, photo analysis, answers; strict `kit-synthesis.v1`; Bahasa source with EN rendering; same fallback and repair policy; failure `BRANDKIT_SYNTHESIS_FAILED`)
- [ ] T032 [US1] Validator `services/api/app/brand/validator.py` and step `pipeline/kit_validator.py` per research R6 (map color refs to code hex, provenance, recomputed contrast, font and preset enums, 4 to 6 presets with one default and `hp_jujur`, clamp LUT deltas onto catalog defaults, banned phrase scan and removal with warnings, category mismatch warning, then `rubric.py` instantiation and weight and gate checks; unfixable -> `BRANDKIT_VALIDATION_FAILED`)
- [ ] T033 [P] [US1] LUT module `services/api/app/brand/lut.py` (recipe to 17-point 3D LUT, trilinear apply, luminance grain after resize, vignette, single unsharp mask) and preview generation in `pipeline/render.py` (512 px JPEG per selected preset on one product working copy)
- [ ] T034 [US1] Render step completion in `services/api/app/brand/pipeline/render.py`: upload logo variants, wordmark, swatches and previews under `drafts/<draftId>/`, write the `brand_kit_draft` (sections, provenance, warnings, 3 font pairings), set brand `status` and `draftId`, emit `brandkit.section_ready` per section as each becomes final, terminal result `{brandId, draftId}`
- [ ] T035 [US1] Auto-start hook per research R17: `BrandService.on_library_ingest_succeeded` called from `services/api/app/runs/kinds/library_ingest.py` terminal success; admits a `brand_kit` run with suggestions when `autoStart == pending` and at least 3 eligible products; sets `followUpRunId` on the ingest result and audit `brand.autostart_triggered`
- [ ] T036 [P] [US1] Setup screen `app/(seller)/app/brand/setup/page.tsx` with `components/brand/{input-picker,quick-questions,processing-disclosure,start-kit-button}.tsx` (pre-selected logo and products from suggestions, "Belum punya logo", five questions pre-filled, disabled state with "butuh N foto produk lagi" and upload shortcut, "Gratis" label, disclosure before the first run)
- [ ] T037 [US1] Live draft screen `app/(seller)/app/brand/review/page.tsx` with `components/brand/{kit-card,kit-progress,section-skeleton,logo-section,palette-section,typography-section,tone-section,photo-style-section,do-dont-section,rules-summary}.tsx` in read mode: subscribe with `lib/hooks/use-run-events.ts`, refetch the draft section on `brandkit.section_ready` (debounced 500 ms), narrate `brandkit.progress.*` steps, logo retake tip and wordmark option, library ingest screen follows `followUpRunId`
- [ ] T038 [US1] Cross-tenant cases in `services/api/tests/brand/test_cross_tenant.py`: tenant A cannot start a kit with tenant B asset ids, cannot read B suggestions, B draft or B run events

**Checkpoint**: US1 demonstrable: live draft from real library assets.

---

## Phase 4: User Story 2 - Review, edit and confirm the kit card (Priority: P1)

**Goal**: The seller edits and confirms; version 1 becomes active with a downloadable brand book.

**Independent Test**: Quickstart B steps 3 and 4: one color swap, one font pairing change, one tone edit, confirm; version active, rubric mirrors edits, brand book downloadable.

- [ ] T039 [US2] Draft edits in `services/api/app/brand/service.py` (`update_draft` per `KitDraftPatch`: palette assign by candidate index or custom hex with `provenance: seller`, font pairing index, tone fields with register-consistent sapaan and emoji bounds, presets selection and default, do and don't, tagline, voice samples, custom banned terms; rerun validator on touched sections and re-instantiate the rubric; blockers list for BLOCKER terms in seller text; `If-Match` -> `BRANDKIT_CONFLICT`)
- [ ] T040 [US2] Confirm per research R10 in `services/api/app/brand/service.py` (`confirm_draft`: refuse with `BRANDKIT_BLOCKED_TERMS`, next version, create-only version doc with `origin`, `meta` and `files`, copy draft files to `v<n>/`, brand book render, brand pointer update with `If-Match`, delete draft, audit `brand.kit_confirmed`); discard (`DELETE` draft, delete draft files, audit `brand.draft_discarded`)
- [ ] T041 [P] [US2] Brand book renderer `services/api/app/brand/brandbook.py` with `services/api/app/brand/templates/brandbook.id.md.j2` and `brandbook.en.md.j2` per research R18 (sections in brand book order, rubric YAML block, no regulated numbers, no em dashes) and `GET /api/v1/brand/kit/versions/{version}/brandbook` read link
- [ ] T042 [US2] Edit UI in `components/brand/`: `color-swap-sheet.tsx`, `custom-color-field.tsx`, `contrast-badge.tsx`, `font-pairing-preview.tsx` (business name in each pairing), `tone-edit-sheet.tsx`, `preset-card.tsx` (preview, default radio, 4 to 6 rule), `do-dont-edit.tsx`, inline banned-term flags, conflict refresh prompt; confirm bar "Pakai Brand Kit ini" in `app/(seller)/app/brand/review/page.tsx`
- [ ] T043 [US2] Active kit page `app/(seller)/app/brand/page.tsx`: kit card in read mode for the active version with read links, "Ubah" (creates a draft from active), "Buat ulang" (to setup), brand book download (id or en)
- [ ] T044 [US2] Cross-tenant cases in `services/api/tests/brand/test_cross_tenant.py`: tenant A cannot patch, confirm or discard tenant B's draft, nor get B's brand book link or version

**Checkpoint**: US1 plus US2 give the full onboarding demo.

---

## Phase 5: User Story 3 - Resolved Brand with UMKM rubric and rules packs (Priority: P1)

**Goal**: Later features resolve `{profile, rubric, rules_packs}` for an exact or active version.

**Independent Test**: Confirm a food kit with Shopee and Instagram; `GET /api/v1/brand/resolved` validates against `resolved-brand.v1`, has pass 75, loop cap 2, the food, halal, marketplace and Meta packs, and the rubric palette equals the profile palette.

- [ ] T045 [US3] `BrandService.resolve` in `services/api/app/brand/service.py` per research R11 (active or exact version, in-process LRU for immutable versions, product reference filtering through the 003 repository with `product.missing` warnings, `regulated` summary with revision, `None` -> `BRAND_KIT_NONE`) and `GET /api/v1/brand/resolved`
- [ ] T046 [P] [US3] Contract test `services/api/tests/contract/test_resolved_brand.py`: resolve output for the fixture tenant validates `resolved-brand.v1` and its rubric validates `rubric.v1`; a hand-built enterprise Resolved Brand (source `brand_book_pdf`, pass 80, loops 3, enterprise fixture rubric) validates unchanged; resolving version 1 after confirming version 2 returns version 1
- [ ] T047 [P] [US3] Rules summary UI `components/brand/rules-summary.tsx` in plain Bahasa (lulus 75 dari 100, maksimal 2 putaran perbaikan, list of gates with friendly text, packs with "belum aktif" badge while unresolved) used on the kit card
- [ ] T048 [US3] Cross-tenant cases in `services/api/tests/brand/test_cross_tenant.py`: tenant A resolve never returns tenant B's brand (with and without version), and the service function refuses a context mismatch

**Checkpoint**: 006, 008 and 012 can build against the resolver.

---

## Phase 6: User Story 4 - Halal and registration details (Priority: P2)

**Goal**: The seller records halal certificates and PIRT/BPOM numbers with format checks and attestation; resolve exposes per-product status.

**Independent Test**: Quickstart E.

- [ ] T049 [P] [US4] Regulated module `services/api/app/brand/regulated.py` (patterns from `config/brand/regulated.yaml`, normalization, expiry and 30-day reminder status at read time, per-product derivation, duplicate (product, type) check, unknown SKU cluster check)
- [ ] T050 [US4] Service and routes for `GET` and `PUT /api/v1/brand/regulated` in `services/api/app/brand/service.py` (attestation required, `REGULATED_FORMAT_INVALID` details per item, revision increment, brand `regulatedRevision` mirror, audit `brand.regulated_updated` with before and after, demo refused); regulated summary and reminders added to `GET /api/v1/brand`
- [ ] T051 [US4] Regulated screen `app/(seller)/app/brand/regulated/page.tsx` with `components/brand/{regulated-form,halal-certificate-card,registration-row,attestation-dialog}.tsx` (product checklist from library clusters, certificate photo picker from the library, inline format hints, "advice, not legal clearance" banner, reminder chips on the kit page)
- [ ] T052 [US4] Cross-tenant cases in `services/api/tests/brand/test_cross_tenant.py`: tenant A cannot read or write tenant B's regulated profile or reference tenant B's SKU clusters or photo assets in a certificate

**Checkpoint**: halal data ready for the Guardian and Composer.

---

## Phase 7: User Story 5 - Version history, regenerate and rollback (Priority: P2)

**Goal**: Safe evolution: regenerate into a draft with diff markers, history, rollback as a new version, runs pinned.

**Independent Test**: Quickstart D.

- [ ] T053 [US5] Versions in `services/api/app/brand/service.py`: `list_versions`, `get_version` (view plus read links), `create_draft_from_active` (`BRANDKIT_DRAFT_EXISTS`), `rollback(version)` through the confirm path with `origin.kind rollback` and `rollbackOf` (`BRANDKIT_ALREADY_ACTIVE`), audit `brand.kit_rolled_back`
- [ ] T054 [US5] Regeneration diff in `services/api/app/brand/pipeline/render.py` and `service.py`: compute `changedFromActive` per section against `basedOnVersion`; `keepFromActive` patch copies sections from the active version and re-instantiates the rubric
- [ ] T055 [P] [US5] Reconciler `services/api/app/brand/reconciler.py` (every 5 minutes: finish confirms whose version exists but pointer lags, clear stale `activeKitRunId` after terminal runs, delete orphan draft folders older than 7 days) registered in the api lifespan
- [ ] T056 [US5] History UI `app/(seller)/app/brand/history/page.tsx` with `components/brand/{version-list,rollback-dialog,diff-marker}.tsx` (versions newest first with confirmer and date, palette dots, view version, rollback confirm, diff markers and "Pakai yang lama" per section on regeneration drafts)
- [ ] T057 [US5] Cross-tenant cases in `services/api/tests/brand/test_cross_tenant.py`: tenant A cannot list, view or roll back tenant B's versions

**Checkpoint**: all stories complete.

---

## Phase 8: Polish and Cross-Cutting Concerns

- [ ] T058 [P] Demo seed: `services/api/seed/brand/t-umkm-busari.json` (answers, business name, fictional regulated data), `services/api/scripts/seed_demo_brand.py` (real `brand_kit` run over the seeded library, confirm as version 1 with `origin.kind seed`, regulated profile; idempotent when `activeVersion >= 1`) and post-provision step `infra/hooks/postprovision.d/61_seed_brand.py` (StepResult per 002 schema)
- [ ] T059 [P] E2E `e2e/brand.spec.ts` (demo login Bu Sari, open kit card, swap accent, confirm, see new version and brand book link; no kit run, no image engine call) in the 002 main/manual Playwright project
- [ ] T060 [P] Docs: `.agent/docs/architecture.md` and `.agent/docs/backend.md` (brand slice, kit workflow, resolver contract), `.agent/docs/folder-structure.md`, `docs/architecture/overall-flow.md` diagram 2 note (kit run, auto-start, versioning), `docs/deployment/00-conventions.md` note that UMKM kit files use `brandkits` and never `brandbooks`; no em dashes
- [ ] T061 Run `scripts/check-no-em-dash.sh`, then quickstart sections A to G on `dev`; record measured SC-001, SC-002, SC-003, SC-004, SC-006, SC-009 values and the SC-007 hallway result (10 test sellers or fewer available, noted) in a results section of `specs/004-auto-brand-kit/quickstart.md`; tune `config/brand/*.yaml` if a target is missed
- [ ] T062 Update `.agent/memory/YYYY-MM-DD.md` and `.agent/memory/README.md` with the session summary

---

## Dependencies & Execution Order

- Setup (T001 to T006) first; Foundational (T007 to T024) blocks every story.
- US1 (T025 to T038) is the MVP and blocks US2 (edits need a draft), US3 (resolve needs a confirmed version, which needs US2's confirm) and US5.
- US2 (T039 to T044) after US1. US3 (T045 to T048) after US2 confirm (T040). US4 (T049 to T052) can start after Foundational in parallel with US1 (separate module and screen); its resolve integration (regulated summary inside T045) is merged when both exist.
- US5 (T053 to T057) after US2.
- Cross-tenant tests: T038, T044, T048, T052, T057 grow one suite (`test_cross_tenant.py`); all must be green before merge.
- Polish after the stories it documents or tests; T058 needs US1 and US2 (and US4 for regulated seed data).

## Parallel Example: Foundational

```text
T007 schema contract test | T008 lint and i18n scripts | T009 catalog parity test
T012 storage | T013 color math | T014 catalogs | T016 permissions and limits | T017 errors
T019 demo allowlist | T022 Server Action shells | T023 telemetry | T024 nav shell
```

## Parallel Example: User Story 1

```text
T027 prepare | T028 logo | T029 palette | T030 photo analyst | T033 LUT and previews | T036 setup screen
then T031 synthesizer -> T032 validator -> T034 render -> T037 live draft screen
```

## Implementation Strategy

1. MVP: Phases 1 to 3 (live draft kit from the library). Demo "Auto Brand Kit card appears" works.
2. Add US2 (edit and confirm) and US3 (resolver): unblocks 006, 008 and 012.
3. Add US4 (halal and registrations): unblocks the halal demo moment in 006.
4. Add US5 (history and rollback) and polish.

## Notes

- Keep BFF routes transport-only; no new Route Handler in this feature.
- Never add tenant ids to bodies, queries, events or responses.
- Rules, thresholds, catalogs and formats are data: change `config/brand/*.yaml`, not code.
- Exactly two logical model calls per kit run (retry and fallback only on failure); no image generation model call; the logo never goes to an image model.
- No em dashes in code, comments, copy or docs.

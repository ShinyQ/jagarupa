# Tasks: Rules Packs and Compliance Engine

**Input**: Design documents from `/specs/008-rules-packs-compliance/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 007 merged (tenancy and roles, audit, error envelope, i18n, demo policy, `dev` deployments and Content Safety blocklists with the 002 postprovision extension point, library consent tags from 003, resolved Brand with category, banned terms, pack references and regulated profile from 004, brief v1, rules hook, pre-check operation, copy document and admission from 006, gate evaluator catalog, text bridge and vision judges from 007).

**Tests**: Mandatory per constitution XIII and II: contract tests (all 008 schemas and examples, every pack file against the pack schema and evaluator catalog, catalog equality, merged brief and event schemas, OpenAPI snapshot, flat lint, blocklist section drift, i18n parity) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: must-refuse and benign fixture suites, bank disclaimer strings, halal date matrix, resolution and tighten-only, no-tier-branch lint, enterprise gate coverage. Live checks run only against `dev` (manual dispatch) and through the unchanged 1-run merge e2e. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US7 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, infra in `infra/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, storage, error codes and message skeletons.

- [ ] T001 [P] Copy `rules-pack.v1`, `rules-evaluators.v1`, `rule-finding.v1`, `resolved-rules.v1`, `copy-rules.v1`, `rule-confirmation.v1`, `rules-llm-judgment.v1` schemas and `examples/*.json` from `specs/008-rules-packs-compliance/contracts/` to `contracts/rules/`
- [ ] T002 [P] Apply `contracts/campaign-brief.v1.patch.json` to `contracts/campaign/campaign-brief.v1.schema.json` (majorConfirmations, `deposito`, enterprise reward, rankingClaim, hasConditions, showsPastPerformance) and add `contracts/campaign/examples/campaign-brief.enterprise-prize.json`
- [ ] T003 [P] Apply `contracts/run-event.rules.patch.json` to `contracts/events/run-event.v1.schema.json`, add `contracts/events/examples/rules.resolved.json`, and merge `openapi.rules.yaml` (including the extended `PrecheckResultV8`) into `contracts/openapi/api.snapshot.json`
- [ ] T004 [P] Add container `rules_packs` (HPK `/tenantId,/id`, no TTL) to `infra/modules/app/cosmos.bicep` and the container list in `docs/deployment/00-conventions.md` and `infra/tools/check_conventions.py`
- [ ] T005 [P] Add 008 error codes (`RULES_UNAVAILABLE`, `RULE_NOT_OVERRIDABLE`, `CONFIRMATION_REASON_INVALID`, `FINDING_NOT_OPEN`, `COUNTERSIGN_FORBIDDEN`, `COUNTERSIGN_NOT_PENDING`, `PACK_NOT_FOUND`) to `services/api/app/core/errors.py` and `errors.*` in `messages/{id,en}.json`
- [ ] T006 [P] Add generic UI messages `rules.advice`, `rules.groups.*`, `rules.warnings.*`, `rules.confirm.*`, `rules.views.*` to `messages/id.json` and `messages/en.json` (rule explanations live in packs, not message files); add tier profile settings `confirmations.countersignRequired` and `confirmations.countersignRole` to the tier profiles config
- [ ] T007 [P] Add optional tenant setting `settings.sector` (`general`, `bank`) to the 001 tenant model in `services/api/app/tenancy/models.py` and seed `bank` for `t-bank-nusantara-prima` in `services/api/scripts/seed_demo.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Pack models, validation, store, resolution, snapshot and hook wiring used by every story.

**CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T008 Pydantic models in `services/api/app/rules/models.py` for Pack, Rule, RuleExtension, Lexicon, Disclaimer, Finding, ResolvedRuleSet, CopyRules, RuleResult, VisionRule, Confirmation, LlmJudgment (JSON Schema compatible with `contracts/rules/`)
- [ ] T009 Pack validation in `services/api/app/rules/validate.py`: schema, per-evaluator params via `$defs[evaluator]` and `secondaryParams`, unique ids, source ids, dates ordered, binding rules per layer, tighten-only for `ruleExtensions`, id registry (packs, 007 Guardian and Slop ids, CH ids), blocklist-flagged lexicons unconditional, em dash rejection
- [ ] T010 [P] Contract tests `services/api/tests/contract/test_rules_contracts.py`: all 008 schemas and examples, flat lint, strict structured-output lint for `rules-llm-judgment.v1`, merged brief and event examples 001 to 008, OpenAPI snapshot diff, pydantic model compatibility
- [ ] T011 Pack store in `services/api/app/rules/store.py`: read latest and specific versions from `rules_packs` with managed identity, `_meta.publishSeq` poll every 60 s, in-memory cache, `_platform` partition never derived from a session; startup load failure sets the hook to refuse admissions with `RULES_UNAVAILABLE`
- [ ] T012 Publish script `services/api/scripts/publish_rules_packs.py`: validate all packs (T009), dry-run diff vs published, immutable writes with fingerprint and metadata, `RULES_PACK_VERSION_EXISTS` and `RULES_PACK_VERSION_NOT_INCREASING`, `publishSeq` bump, `--write-blocklists` generated sections in `infra/data/blocklists/{jr-id-terms,jr-brand-banned}.txt`, then `jrhooks.blocklists.sync()`; plus `infra/hooks/postprovision.d/50_rules_packs.py` calling it
- [ ] T013 [P] Selection config `services/api/rules_packs/selection.yaml` and loader `services/api/app/rules/selection.py` (global, tiers, categories mirroring 004 `category_packs.yaml`, sectors, channel pass-through) with a test that the category mapping agrees with 004
- [ ] T014 Resolution in `services/api/app/rules/resolve.py`: latest effective version per pack, merge order global > tier > category > tenant > brand, tighten-only extensions (weakening ignored with warning), 004 banned terms merged per group, rule date status and notice windows (Asia/Jakarta), unresolved channel and missing packs kept with `RUL-PACK-01`, lagging references, fingerprint, cache
- [ ] T015 Test `services/api/tests/rules/test_resolve.py`: layer order, tighten-only acceptance and rejection, latest effective version, lagging flag, unresolved pass-through, date status, deterministic fingerprint, 004 placeholders resolve `resolved: true`
- [ ] T016 [P] Normalization and derived flags: `services/api/app/rules/normalize.py` (profiles `none`, `basic`, `slang_id` from `rules_packs/_normalization.yaml`, offset maps) and `services/api/app/rules/flags.py` (brief flags per data-model section 7)
- [ ] T017 Findings utilities `services/api/app/rules/findings.py`: fingerprints, message keys, severity cap and notice mapping, conversion to 006 `PrecheckFinding` and 007 guardian finding shapes
- [ ] T018 Evaluator registry `services/api/app/rules/evaluators/registry.py` and engine skeleton `services/api/app/rules/engine.py` (stage filter, deterministic phase, rule results for every resolved rule, delegated and vision rule outputs); contract test that every evaluator id in the catalog has an implementation
- [ ] T019 Hook wiring: additive protocol methods with safe defaults in `services/api/app/campaign/hooks/rules.py` (`resolve`, `text_checks`, `vision_rules`, `generation_constraints`, `channel_checks`); `RulesHookImpl` in `services/api/app/rules/hook_impl.py` registered at api startup replacing the 006 default
- [ ] T020 Run snapshot: write `run_rules_snapshot` in the 006 brand-context step (`services/api/app/campaign/workflow.py` via the hook), emit `rules.resolved`, add `packVersions` and `rulesFingerprint` to admission records and audit (`services/api/app/campaign/admission.py`), and update the 004 resolve (`services/api/app/brand/service.py`) so non-channel pack references report `resolved: true` with the version used (FR-017)
- [ ] T021 [P] No-tier-branch lint `services/api/tests/rules/test_no_tier_branch.py` over `app/rules/` and em dash check over `services/api/rules_packs/`
- [ ] T022 [P] Telemetry `services/api/app/rules/telemetry.py`: `jr.rules.*` spans with `jagarupa.*` attributes (no text) and `jr_rules_findings_total`

**Checkpoint**: Packs publish, resolve and snapshot; hook registered; contracts green.

---

## Phase 3: User Story 1 - UMKM pre-check and must-refuse (Priority: P1) MVP

**Goal**: Deterministic pre-check of UMKM briefs with explainable findings; BLOCKER refuses, MAJOR needs a reason, MINOR warns.

**Independent Test**: Must-refuse and benign UMKM fixtures through `POST /api/v1/campaigns/precheck` and admission on the UMKM demo tenant (spec US1).

- [ ] T023 [P] [US1] Lexicon evaluator `services/api/app/rules/evaluators/lexicon.py`: word boundaries, terms and per-token patterns, exceptions masking, `unless` conditions (`brief_no_conditions`, `promo_matches_free_offer`, `source_and_period_supplied`, `valid_halal_certificate`), suggestions, offsets
- [ ] T024 [P] [US1] Brief comparison evaluator `services/api/app/rules/evaluators/brief_compare.py` (numbers, discounts, prices, periods vs typed brief values with expected and found)
- [ ] T025 [P] [US1] Profile evaluators `services/api/app/rules/evaluators/profile_halal.py` (mark and wording require valid certificate, expiring notice) and `profile_registration.py` (display type on file, number matches, never BPOM when PIRT only) using the 004 resolved regulated summary on the check date
- [ ] T026 [US1] Author UMKM packs from `contracts/pack-catalog.md`: `services/api/rules_packs/global/{uupk-id,epi-id,pdp-id,ai-disclosure,safety-id}@1.yaml`, `tier/umkm@1.yaml`, `category/{food-id,beverage-id,cosmetics-id,fashion-id,craft-id,general-id}@1.yaml`, `reg/{halal-id,bpom-food-id,bpom-cos-id}@1.yaml` (lexicons incl. `bikin langsing`, `menyembuhkan`, `100% halal`; sources; reasons; seller and console explanations in Bahasa and English; all `verified: false`)
- [ ] T027 [US1] Pre-check implementation in `services/api/app/rules/engine.py` (`precheck`, deterministic only) and `PrecheckResultV8` in the 006 pre-check route `services/api/app/api/v1/campaigns.py` (packVersions, rulesFingerprint, adviceLabel, confirmRequiredFingerprints)
- [ ] T028 [US1] Admission (`services/api/app/campaign/admission.py`): refuse on BLOCKER (`CLAIM_BLOCKED` with findings), require `majorConfirmations` with valid reasons for every open MAJOR fingerprint (`CLAIM_CONFIRMATION_REQUIRED`, `CONFIRMATION_REASON_INVALID`), refuse any confirmation of a BLOCKER (`RULE_NOT_OVERRIDABLE`)
- [ ] T029 [P] [US1] Fixture suites `services/api/tests/rules/fixtures/{must_refuse_umkm,benign_umkm}.yaml` (at least 40 benign claims) and test `services/api/tests/rules/test_precheck_umkm.py` (100% must-refuse with rule ids, 0 BLOCKER and at most 5% MAJOR on benign, pre-check engine time under 70 ms)
- [ ] T030 [P] [US1] Catalog test `services/api/tests/contract/test_pack_catalog.py`: every rule id in `pack-catalog.md` exists in exactly one pack with the listed severity, check type and evaluator
- [ ] T031 [P] [US1] UI primitives in `components/rules/`: `finding-card.tsx` (rule id chip, highlighted quote, suggestion, source disclosure), `finding-groups.tsx` (BLOCKER, MAJOR, MINOR, INFO), `advice-label.tsx`, `confirm-major-sheet.tsx` (Dialog on console, Sheet on PWA, reason radio group plus "Lainnya" 10 to 300 characters)
- [ ] T032 [US1] Upgrade `components/campaign/precheck-panel.tsx` on both Studio surfaces to the new primitives with 400 ms debounce, disabled start on BLOCKER, collected MAJOR confirmations sent as `majorConfirmations`; types in `lib/types/rules.ts`

**Checkpoint**: UMKM hero moment works end to end on `dev`.

---

## Phase 4: User Story 2 - Bank disclaimers and regulated wording (Priority: P1)

**Goal**: OJK and LPS rules, exact required disclaimers by product and promo type, Bahasa mandatory.

**Independent Test**: Bank fixture set through pre-check and copy checks (spec US2).

- [ ] T033 [P] [US2] Language evaluator `services/api/app/rules/evaluators/language.py` (Bahasa required in languages and copy, English supplement only)
- [ ] T034 [P] [US2] Required disclaimer evaluator `services/api/app/rules/evaluators/required_disclaimer.py`: typed placeholders from `brief.*`, `tenant.*`, `pack.*`, locale formatting (ID and EN), supplement English, missing input finding with `missingField`, LPS stricter-wins with `RUL-DATA-02`, directives (`no_regulator_logo`, `specimen_on_money`, `ai_label`)
- [ ] T035 [US2] Author bank packs from `contracts/pack-catalog.md`: `services/api/rules_packs/reg/{ojk-id,lps-id}@1.yaml` (LF-01 to LF-10 exact strings, lexicons from brand book 6.3 with security-education exceptions, `lpsGuaranteeRatePercent`), `tier/enterprise@1.yaml`, REG-AI rules in `global/ai-disclosure@1.yaml`, REG-SAFE-01 in `global/safety-id@1.yaml`, and `seed/tenants/t-bank-nusantara-prima@1.yaml` (explanations in both languages and audiences)
- [ ] T036 [US2] `copy_checks` deterministic phase in `services/api/app/rules/engine.py` returning `copy-rules.v1` with required disclaimers, directives, banned lists, generation constraints; attach disclaimers (extended fields) and `directives[]` to the 006 copy document (`services/api/app/campaign/copywriter.py`), exact strings never passed to the model
- [ ] T037 [P] [US2] Tests `services/api/tests/rules/test_bank_rules.py`: each banned category BLOCKER, "terdaftar dan diawasi" BLOCKER, EN-only BLOCKER, missing terms URL names the field, disclaimer list and exact strings per product type (tabungan, deposito, kartu_kredit, pinjaman, kpr, qris_merchant) and promo (prize, cashback, ranking, past performance), rate above and below the LPS parameter

**Checkpoint**: Bank flow produces exact LF strings and refuses regulated wording.

---

## Phase 5: User Story 3 - Versioned data, frozen schema, pack versions everywhere (Priority: P1)

**Goal**: Wording changes by new pack version only; every result cites versions; runs pinned.

**Independent Test**: Publish version 2 of a pack on `dev` and verify behavior (spec US3).

- [ ] T038 [US3] Slop Detector pack: `services/api/rules_packs/global/slop-detector@1.yaml` (`kind: slop_definition`) and `slop-detector.v1.yaml` equal to 007 `slop_detector.yaml`; pack-backed `SlopDefinitionProvider` registered in `hook_impl.py` with the 007 file provider as startup fallback
- [ ] T039 [US3] Test `services/api/tests/rules/test_versioning.py`: version immutability and increase, publish of a changed lexicon picked up after `publishSeq` change, running-run snapshot keeps old versions, pack versions present on pre-check, copy rules, Guardian verdict mapping and audit
- [ ] T040 [US3] Publish all packs to `dev` via the postprovision step, verify `_meta.publishSeq`, blocklist sections applied, and a wording change reaching a new pre-check within 5 minutes (SC-006); record in `.agent/memory`

**Checkpoint**: Rules are data; audit reproducible.

---

## Phase 6: User Story 4 - In-run copy and image text checks, LLM second (Priority: P2)

**Goal**: Copy checks with the LLM pass; OCR text checks at the final gate; Guardian gates evaluated.

**Independent Test**: Copy and OCR fixtures plus the enterprise rubric gate coverage test (spec US4).

- [ ] T041 [US4] LLM pass `services/api/app/rules/llm.py` and `evaluators/llm_text.py`: `chat` (Luna `xhigh`) structured output `rules-llm-judgment.v1`, 45 s timeout, one `chat-fallback` (Sol `high`) retry, copy as delimited data, verbatim span check, unknown ids dropped, MAJOR cap unless corroborated, skip on deterministic BLOCKER, `RUL-LLM-01` on unavailability, usage to `usage_ledger`
- [ ] T042 [US4] `text_checks` for `in_loop` and `final` in `engine.py` (deterministic only; final verifies every required disclaimer in OCR text with the `ocrProfile`) and vision and delegated rule outputs (`evaluators/vision.py`, `evaluators/delegated.py`)
- [ ] T043 [US4] 007 integration: `services/api/app/guardian/checks/text/rules_bridge.py` uses `text_checks`, `ruleResults` and `visionRules` (vision rule instructions added to first-pass and final-judge prompts in `services/api/app/guardian/vision/prompts.py`); update `services/api/config/guardian_gates.yaml` with `rules_hook` and `vision` evaluators for pack gates; add `generationConstraints` to 006 shot spec constraints (`services/api/app/campaign/art_director.py`)
- [ ] T044 [P] [US4] Tests `services/api/tests/rules/test_copy_and_text_checks.py` (LLM stubbed only at the client boundary in unit tests: cap, verbatim drop, skip on BLOCKER, unavailable path) and `test_enterprise_gate_coverage.py` (resolve the enterprise fixture rubric: no gate `not_evaluated` for a missing rules evaluator, SC-012)
- [ ] T045 [US4] Live test `services/api/tests/live/test_rules_live.py` on `dev` (3 copies incl. paraphrased cure claim, fallback path; manual dispatch)

**Checkpoint**: 007 text gates no longer `not_evaluated` for missing rules evaluators.

---

## Phase 7: User Story 5 - MAJOR confirmation with reason, BLOCKER never (Priority: P2)

**Goal**: Recorded confirmations and enterprise countersign, readable by 010.

**Independent Test**: Confirmation flows on both tiers (spec US5).

- [ ] T046 [US5] Confirmations service `services/api/app/rules/confirmations.py`: create (idempotent by fingerprint, reason validation, BLOCKER, MINOR and INFO refused), status by role and tier data (UMKM `final`, enterprise non-compliance `pending_countersign`, compliance `countersigned`), countersign (compliance only), invalidation on changed evidence, audit entries without reason text; admission writes pre-check confirmations after run creation
- [ ] T047 [US5] Routes `services/api/app/api/v1/rules.py`: `GET /api/v1/runs/{runId}/rules`, `POST .../rules/confirmations`, `POST .../confirmations/{id}/countersign` (run ownership 404, demo refusal for the two mutations through the 001 policy)
- [ ] T048 [P] [US5] Server Actions `lib/actions/rules/{getRunRules,confirmFinding,countersign}.ts` and a run "Perlu konfirmasi" section using `confirm-major-sheet` on the seller result view and console run page (status badges `final`, `menunggu tanda tangan Compliance`, `countersigned`)
- [ ] T049 [P] [US5] Tests `services/api/tests/rules/test_confirmations.py`: BLOCKER refused at every stage and via the brief, MAJOR without reason refused, role matrix, countersign by non-compliance refused, changed fingerprint requires new confirmation, audit contents without reason text

**Checkpoint**: Override policy enforced and auditable.

---

## Phase 8: User Story 6 - Halal lifecycle and the 18 Oct 2026 mandate (Priority: P2)

**Goal**: Halal mark and wording follow certificate status by date; `HAL-05` notice then MAJOR.

**Independent Test**: Halal date matrix and the Studio toggle (spec US6).

- [ ] T050 [P] [US6] `profile_halal_mandatory` evaluator `services/api/app/rules/evaluators/profile_halal.py` (mandatory categories, exempt answer, notice window) and `halal_mark` directive with certificate id and `validUntil`; upload the operator-supplied official mark to `assets/platform/marks/halal-bpjph.png` and reference it for the vision rules
- [ ] T051 [US6] Studio halal toggle shown only for products with `valid` or `expiring` certificates, expiring reminder, and `HAL-05` notice banner (`components/campaign/regulated-toggles.tsx`)
- [ ] T052 [P] [US6] Test `services/api/tests/rules/test_halal_dates.py`: valid, expiring, expired, none across 2026-08-18, 2026-08-19, 2026-10-17, 2026-10-18; expiry between pre-check and final gate; `tidak_perlu` exemption; no halal directive without a valid certificate on the check date (SC-008)

**Checkpoint**: Halal hero moment consistent through the whole run.

---

## Phase 9: User Story 7 - Read-only rules views (Priority: P3)

**Goal**: Console and seller views of active packs and rules.

**Independent Test**: Views on both demo tenants (spec US7).

- [ ] T053 [US7] Routes in `services/api/app/api/v1/rules.py`: `GET /api/v1/rules/active`, `POST /api/v1/rules/preview`, `GET /api/v1/rules/packs/{namespace}/{name}/versions`, `GET .../versions/{version}` (binding stripped, other tenants' packs `PACK_NOT_FOUND`)
- [ ] T054 [P] [US7] Server Actions `lib/actions/rules/{getActiveRules,previewRules,listPackVersions,getPackVersion}.ts`, and add the read-like `POST /api/v1/rules/preview` to the demo allowlist in `lib/demo/demo.config.ts` (confirmations and countersign stay refused for demo, FR-066)
- [ ] T055 [US7] Console pages `app/(console)/console/rules/page.tsx` and `app/(console)/console/rules/[namespace]/[name]/page.tsx` with `components/rules/{rules-table,rule-detail,pack-version-list,preview-form}.tsx` (DataTableShell, lagging flags, advice label, no edit controls) and nav entry for all enterprise roles
- [ ] T056 [P] [US7] Seller page `app/(seller)/app/rules/page.tsx` ("Aturan yang dicek", grouped by topic, advice label, mobile-first)

**Checkpoint**: Transparency views live.

---

## Phase 10: Polish and Cross-Cutting Concerns

- [ ] T057 [P] Cross-tenant suite `services/api/tests/tenancy/test_rules_cross_tenant.py`: tenant packs, pack versions, preview, run rules, snapshots, confirmations and countersign of another tenant are not found or refused (FR-065, SC-011)
- [ ] T058 [P] Explanation completeness test for every rule in every pack (both languages, both audiences, placeholders match evaluator params) in `services/api/tests/contract/test_rules_messages.py`, i18n parity for generic `rules.*` chrome, and advice label presence on every `verified: false` rendering path (SC-009)
- [ ] T059 [P] Extend the merge-only e2e `e2e/studio.spec.ts` (still 1 run) to assert a BLOCKER on the must-refuse claim before correction and the `rules.resolved` event after start
- [ ] T060 [P] Documentation: `.agent/docs/architecture.md` and `.agent/docs/backend.md` (rules slice, packs, resolution, hook methods), `docs/architecture/overall-flow.md` diagram 4 note (text checks from packs, vision rule instructions), `docs/deployment/00-conventions.md` (container, postprovision step), `.agent/memory` session log
- [ ] T061 [P] Hallway test with 5 sellers on pre-check findings (SC-010: at least 4 of 5 say what to change); record copy fixes in `messages/{id,en}.json` and `.agent/memory`
- [ ] T062 Run quickstart sections 1 to 7 on `dev`, record results in `.agent/memory`, and run `scripts/check-no-em-dash.sh` plus `grep -rn $'\u2014' specs/ services/api/rules_packs/`

---

## Dependencies and Execution Order

- Setup (T001 to T007) before Foundational (T008 to T022).
- Foundational blocks all stories. T009 needs T008; T011 and T012 need T009 and T004; T014 needs T011 and T013; T015 needs T014; T018 needs T016 and T017; T019 needs T014 and T018; T020 needs T019.
- US1 (T023 to T032) is the MVP; evaluators T023 to T025 in parallel; T026 needs T009; T027 needs T023 to T026; T028 needs T027; T032 needs T031 and T027.
- US2 (T033 to T037) can start after Foundational in parallel with US1 (different evaluators and packs); T036 needs T034 and T035.
- US3 (T038 to T040) needs US1 and US2 packs authored (T026, T035) for T040.
- US4 (T041 to T045) needs T036; T043 touches 007 and 006 files and should land after 007 is merged.
- US5 (T046 to T049) needs T028; US6 (T050 to T052) needs T025 and T026; US7 (T053 to T056) needs T014.
- Polish after the stories it touches; the e2e extension (T059) after US1 and T020.

## Parallel Example: User Story 1

```text
T023 lexicon.py | T024 brief_compare.py | T025 profile_halal.py + profile_registration.py | T029 fixtures | T030 catalog test | T031 components/rules/*
```

## Implementation Strategy

1. MVP: Setup, Foundational, US1 (UMKM pre-check with must-refuse) on `dev`; the demo "rules enforced" moment works.
2. Add US2 (bank disclaimers and wording) and US3 (versioning proof) for the P1 set.
3. Add US4 (copy and final text checks with the LLM pass, 007 gate coverage), then US5 (confirmations for 010) and US6 (halal lifecycle).
4. Add US7 views; polish last. Rule wording changes after this point are pack versions only.

# Tasks: Brand Guardian and Slop Detector

**Input**: Design documents from `/specs/007-guardian-and-slop-detector/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 006 merged (tenancy, run lifecycle, envelope and SSE, usage ledger, audit, blob path helper and read links, `dev` deployments and Vision resource from 002, LibraryAsset cutouts from 003, resolved Brand and rubric from 004, generation safety results from 005, hook registry, verdict v1, candidate and composite records, events and workflow from 006).

**Tests**: Mandatory per constitution XIII and II: contract tests (merged verdict and event schemas with examples, 007 schemas, OpenAPI snapshot, flat lint, i18n parity) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: aggregation and escalation truth tables, code check fixtures on synthetic images, no-tier-branch lint, 006 edge test update. Live checks run only against `dev` on stored images (manual dispatch) and through the unchanged 1-run merge e2e. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US7 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration, copy, error codes and dependencies.

- [ ] T001 [P] Apply `specs/007-guardian-and-slop-detector/contracts/guardian-verdict.v1.patch.json` to `contracts/campaign/guardian-verdict.v1.schema.json` and copy `examples/guardian-verdict.{in-loop,final}.json` to `contracts/campaign/examples/`; copy `vision-judgment.v1`, `composed-asset-input.v1`, `guardian-report.v1`, `guardian-calibration.v1`, `slop-detector.v1`, `guardian-gates.v1` schemas and their examples to `contracts/guardian/`
- [ ] T002 [P] Apply `specs/007-guardian-and-slop-detector/contracts/run-event.guardian.patch.json` to `contracts/events/run-event.v1.schema.json` (finding, verdict and agent step properties, route values `composer_recompose` and `finish`) and add `contracts/events/examples/{guardian.finding.slop,guardian.verdict.final}.json`; merge `openapi.guardian.yaml` into `contracts/openapi/api.snapshot.json`
- [ ] T003 [P] Author `services/api/config/slop_detector.yaml` (version 0.1.0) from doc 20 section 3 with criteria weights, all `SLP-C*`, `SLP-T05` to `SLP-T08`, `SLP-V*` checks (`SLP-V07` with `applies: false`), stages and conditions per data-model section 6, gates `SLP-G01` to `SLP-G03`, and `banned_phrases_ref` to the 006 seed list
- [ ] T004 [P] Author `services/api/config/guardian_calibration.yaml` (version 0.1.0, `status: uncalibrated`, judge margin 8, OCR values, per-check initial thresholds from doc 20 section 3 and doc 19 section 2.5 per data-model section 7)
- [ ] T005 [P] Author `services/api/config/guardian_gates.yaml` (criteria stage map per research R2; evaluators for UMKM template gates, the 22 brand book gates with `REG-AUD-01` and `REG-HITL-01` delegated to 010 and `REG-PDP-01` to 003, Slop gates and `REG-SAFE-01`) and `services/api/config/guardian_messages.yaml` (rule id to seller and console message keys and params)
- [ ] T006 [P] Add i18n keys to `messages/id.json` and `messages/en.json`: `guardian.rules.<ruleId>.{seller,console}` for every Guardian-owned rule id (data-model section 13) and `REG-SAFE-01` review and block variants, `guardian.groups.{fixed,remade,check}`, `guardian.slider.*`, `guardian.report.*` (columns, filters, gate results, judges, calibration badge "ambang belum dikalibrasi"), `guardian.phases.*` for timeline narration, `errors.<CODE>` for `specs/007-guardian-and-slop-detector/contracts/error-codes.md`; Bahasa written natively, casual seller and formal console variants
- [ ] T007 [P] Add error codes `GUARDIAN_REPORT_UNAVAILABLE`, `GUARDIAN_EVIDENCE_NOT_FOUND`, `GUARDIAN_CONFIG_INVALID` to `services/api/app/core/errors.py`
- [ ] T008 [P] Add `scikit-image` and `opencv-python-headless` to `services/api/pyproject.toml` via `uv add`, vendor `services/api/models/yunet_face.onnx` and `services/api/models/palm_detector.onnx` with version and license notes in `services/api/models/README.md`, and copy them in the api Dockerfile
- [ ] T009 [P] Add app settings `GUARDIAN_CALIBRATION_FILE` and `GUARDIAN_CODE_WORKERS=2` to the `ca-jr-api` configuration and `docs/deployment/04-identity-rbac-config-secrets.md`; confirm `JUDGE_ESCALATION_MODE`, `JUDGE_BORDERLINE_MARGIN`, `GUARDIAN_FIRST_PASS_DEPLOYMENT`, `AZURE_VISION_ENDPOINT` are present

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Models, config loaders, aggregation, escalation, repository, clients, evidence, engine skeleton, hook registration, contract and isolation harness. Blocks every user story.

- [ ] T010 [P] Contract test `services/api/tests/contract/test_guardian_contracts.py`: 007 schemas valid 2020-12; the merged verdict schema accepts the 006 and 007 examples; the merged event schema accepts all examples and rejects a wrong payload per changed type; vision judgment schema is strict (every property required, `additionalProperties: false`); config YAML instances validate; no `anyOf`, `oneOf`, `allOf`
- [ ] T011 [P] Extend `scripts/lint-mcp-schemas.mjs` to lint `contracts/guardian/*.json` and `scripts/check-i18n.mjs` to require `guardian.rules.<ruleId>.{seller,console}` in both languages for every rule id in `slop_detector.yaml`, `guardian_messages.yaml` and data-model section 13, plus `errors.<CODE>` for 007 codes
- [ ] T012 [P] Pydantic models in `services/api/app/guardian/models.py` (VerdictExt, Finding, CriterionScore, GateResult, JudgeInfo, PhaseInfo, VisionJudgment, ComposedAssetInput, CalibrationFile, SlopDefinition, GateCatalog, GuardianReport) with `services/api/tests/contract/test_guardian_models.py` asserting `model_json_schema()` compatibility with `contracts/guardian/*.json` and the merged verdict schema
- [ ] T013 [P] Config loaders in `services/api/app/guardian/definition.py` and `services/api/app/guardian/calibration.py`: `SlopDefinitionProvider` (file-backed, registrable for 008), gate catalog, calibration with engine override precedence (engine > check > default), uncalibrated MINOR cap; startup validation raising `GUARDIAN_CONFIG_INVALID` (weights sum to 100, gate checks exist, thresholds referenced exist)
- [ ] T014 [P] Applicability and renormalization in `services/api/app/guardian/applicability.py`: filter criteria, checks and gates by stage and conditions (`product_present`, `people_present`, `copy_present`, `layout_present`, `generative_channel`), rubric criteria stage map with final-only default, weight renormalization, `not_applicable` results
- [ ] T015 Aggregation in `services/api/app/guardian/aggregate.py` per data-model section 9 (criteria scores, brand and slop scores, gate results, safety mapping, verdict, gated score, suggested route, `resolvedRuleIds`) plus truth-table test `services/api/tests/guardian/test_aggregate.py` (exactly one verdict value per case; post-fixable gate failure never `fail`; `needsReview` never `pass`; `not_evaluated` gate never `pass`; slop below 60 always `fail`; uncalibrated caps)
- [ ] T016 [P] Escalation policy in `services/api/app/guardian/vision/escalation.py` per data-model section 10 using the resolved profile `judgeEscalation` and margin, plus truth-table test `services/api/tests/guardian/test_escalation.py` (borderline bands, vision gate failure, `always` loop-ending cases, final stage, short-circuit)
- [ ] T017 [P] Repository in `services/api/app/guardian/repository.py`: `guardian_verdict` docs in `jr/runs` keyed `/tenantId` first with idempotent create-or-get by `gv-<runId>-<subjectId>-<stage>-<attempt>`; `output_fingerprints` in `jr/brands` (ring of 30, float16 base64 embeddings, etag retry)
- [ ] T018 [P] Clients in `services/api/app/guardian/clients/vision_read.py` and `services/api/app/guardian/clients/vision_embed.py`: Read 4.0 and multimodal embeddings 4.0 REST on `AZURE_VISION_ENDPOINT` with managed identity token, downscale to at most 1536 px JPEG, 1 retry with backoff, timeouts, typed results (words with polygons and confidence; 1024 d vector)
- [ ] T019 [P] Evidence in `services/api/app/guardian/evidence.py`: crops (OCR regions, fidelity pair at equal size), annotated overview, size caps (200 KB crop, 400 KB overview), writes via the 001 path helper under `.../runs/<runId>/guardian/<verdictId>/`
- [ ] T020 [P] Telemetry in `services/api/app/guardian/telemetry.py`: spans `jr.guardian.evaluate` and children per phase and external call with `jagarupa.*` attributes (research R17), redaction (no pixels, prompts, copy)
- [ ] T021 Engine skeleton in `services/api/app/guardian/engine.py`: `evaluate(ctx, subject, stage)` with phase order, bounded code pool (`GUARDIAN_CODE_WORKERS`), regenerate-gate short-circuit, idempotency via repository, cancellation checks between phases, usage capture to `usage_ledger`, versions block, audit entry; check registry interface for code, text and vision checks
- [ ] T022 Hook registration in `services/api/app/guardian/hooks_impl.py` (`GuardianGateImpl`, `FinalGateImpl` stub returning `not_evaluated` until US4) registered at api startup via `hooks.register`; extend the 006 startup model policy guard to Guardian deployments (`GUARDIAN_FIRST_PASS_DEPLOYMENT`, `vision-judge`, `chat-fallback`): refuse `max`, Sol above `high`, Astra
- [ ] T023 [P] No-tier-branch lint `services/api/tests/guardian/test_no_tier_branch.py` failing on `tier ==` or `tier in` under `services/api/app/guardian/`, and cross-tenant harness fixtures in `services/api/tests/tenancy/conftest.py` reused by T060

**Checkpoint**: Contracts, config, aggregation and engine skeleton ready; hooks registered.

---

## Phase 3: User Story 1 - In-loop Guardian judges the base image cheapest first (Priority: P1) MVP

**Goal**: Real in-loop verdicts in the frozen contract with code, text and vision first-pass phases.

**Independent Test**: Quickstart sections 2 and 3 (steps 1 and 2): a UMKM run on `dev` gets a schema-valid in-loop verdict with ordered phases, only known rule ids, and routes on it.

- [ ] T024 [P] [US1] Palette checks in `services/api/app/guardian/checks/code/palette.py` (`BRD-PAL-01` share within CIEDE2000 12 of rubric palette on a 256 px downscale, `BRD-PAL-02` forbidden color areas per rubric `forbidden`)
- [ ] T025 [P] [US1] Color and grade checks in `services/api/app/guardian/checks/code/color_grade.py` (`SLP-C01` colorfulness relative to brand approved references with absolute band, `SLP-C02` clipping, `SLP-C03` teal-orange, `SLP-C05` halo, `SLP-C06` noise floor), all `fix: post`
- [ ] T026 [P] [US1] OCR check base variant in `services/api/app/guardian/checks/code/ocr.py` (`SLP-C07`: words with confidence and length thresholds outside the composite product region; words inside feed label fidelity; `GRD-OCR-01` fallback asking the vision judge for `visibleText`)
- [ ] T027 [P] [US1] Fidelity check in `services/api/app/guardian/checks/code/fidelity.py` (`SLP-C09` pHash, masked SSIM with composited or rendered threshold, mean CIEDE2000, embedding cosine, label ratio; missing embedding reported via `GRD-EMB-01`; decides `SLP-G02` and `PROD-01`; `post` to composer; evidence pair)
- [ ] T028 [P] [US1] Sameness check in `services/api/app/guardian/checks/code/sameness.py` (`SLP-C08` vs the brand's last 30 fingerprints; fingerprint append when the in-loop verdict ends the loop: pass, no regenerate finding, or loop equals cap)
- [ ] T029 [P] [US1] Composition checks in `services/api/app/guardian/checks/code/composition.py` (`SLP-C10` centroid and recent centered share, `SLP-C11` edge density and luminance std in the shot spec negative-space zone) and grounding in `services/api/app/guardian/checks/code/grounding.py` (`SLP-C12`)
- [ ] T030 [P] [US1] People presence and skin proxy in `services/api/app/guardian/checks/code/people.py` and `services/api/app/guardian/checks/code/skin.py` (YuNet faces, palm detector hands on 640 px; sets `people_present`; face and hand crops for the judge; `SLP-C04` only as a trigger, never a gate)
- [ ] T031 [US1] Fixture tests `services/api/tests/guardian/test_code_checks.py` on small synthetic images: palette share and forbidden area, clipping, identical versus recolored versus warped fidelity crops, clutter in the text zone, product-region OCR exclusion logic (with a stubbed word list, no Azure)
- [ ] T032 [P] [US1] Text bridge in `services/api/app/guardian/checks/text/rules_bridge.py`: call the 006 `RulesHook` for text visible in the image (in-loop) and map its findings with pack rule ids and message keys; no rule wording in 007 code
- [ ] T033 [US1] Vision first pass in `services/api/app/guardian/vision/{prompts,schema,judge}.py`: one combined structured-output call on `GUARDIAN_FIRST_PASS_DEPLOYMENT` at `CHAT_REASONING_EFFORT` with applicable brand and slop vision criteria, allowed rule ids and routes per rule, code metrics summary, OCR boxes, shot spec, cutout and candidate crop, people crops; images at most 1536 px; cached brand prefix; drop unknown rule ids, disallowed routes and contradictions of code-decided checks into `judgeWarnings`; clamp regions
- [ ] T034 [US1] Safety mapping in `services/api/app/guardian/safety.py` for the in-loop stage: read the 005 generation safety result; analyze with Content Safety first when the engine filter is not verified and no result exists; map 0, 2, 4+ per FR-040; fail closed with `IMAGE_SAFETY_UNAVAILABLE` evidence
- [ ] T035 [US1] Wire `GuardianGateImpl` through the engine for `in_loop`: phases, aggregation, `previousVerdictId` and `resolvedRuleIds` from the prior loop, evidence writes, storage, return VerdictExt to 006
- [ ] T036 [US1] Events in `services/api/app/guardian/engine.py` via the 006 event mapper: `agent.step` for `guardian` with `phase`, `guardian.finding` per finding (gate, method, status, message keys only), `guardian.verdict` with `hardGateFailures`, `calibrationStatus`, `escalated`; no fix hints or free text
- [ ] T037 [US1] Live test `services/api/tests/live/test_guardian_live.py` (manual dispatch, stored images only): signboard text short-circuits with `SLP-G01`, recolored product yields `SLP-C09` post, clean composite passes for UMKM with judge `first_pass`, usage entries recorded, and the code phase duration from `jr.guardian.code` spans stays under 3 s at p95 over the fixed images (FR-020)

**Checkpoint**: The 006 loop runs on real verdicts; MVP demo on `dev`.

---

## Phase 4: User Story 2 - Slop Detector gate and fix-in-post routing (Priority: P1)

**Goal**: Separate slop score and band, three hard gates, post findings never consume loops, regenerate findings target shot spec fields.

**Independent Test**: Quickstart section 2 plus a calibration-set pass: slop score and slop findings per image; post-only verdicts routed to the Composer without a loop; seeded anatomy errors fail `SLP-G03`.

- [ ] T038 [US2] Slop vision checks in the first-pass prompt and schema mapping (`SLP-V01` to `SLP-V06`, `SLP-V08` to `SLP-V10`; `SLP-V02` BLOCKER with region deciding `SLP-G03` only when `people_present`) in `services/api/app/guardian/vision/prompts.py`
- [ ] T039 [US2] Shot spec field mapping for regenerate findings in `services/api/config/slop_detector.yaml` and `services/api/app/guardian/aggregate.py` (for example `SLP-C11` to `negativeSpace`, `SLP-V05` to `scene` and `props`, `SLP-C10` to `composition`, `SLP-V03` to `lighting`)
- [ ] T040 [US2] 006 routing alignment in `services/api/app/campaign/workflow.py` and `services/api/app/campaign/executors/guardian.py`: forward all `post` findings to the Composer on every route to the Copywriter; `refine` without regenerate findings ends the loop without consuming one (outcome `needs_review` unless the final gate passes); update `services/api/tests/campaign/test_workflow_edges.py` truth table accordingly
- [ ] T041 [US2] Test `services/api/tests/guardian/test_slop_gate.py`: slop 64 gives `refine`, 55 gives `fail`, post-only saturation case yields only post findings, anatomy BLOCKER marks borderline and fails `SLP-G03`, sameness MINOR regenerate hint

**Checkpoint**: Anti-slop gate active; cheap issues fixed in post.

---

## Phase 5: User Story 3 - Two-stage judging with escalation (Priority: P1)

**Goal**: Final judge on Sol `high` when borderline (UMKM) or on loop-ending evaluations (enterprise), with fallback and no silent pass.

**Independent Test**: 10 prepared base images on `dev` with UMKM and enterprise profiles: escalation exactly where expected; both judgments stored; no disallowed model or effort used.

- [ ] T042 [US3] Final judge call in `services/api/app/guardian/vision/judge.py`: `vision-judge` at `JUDGE_REASONING_EFFORT`, distinct independent instruction, no first-pass scores, same schema; its vision criteria and findings replace the first pass; both judgments stored
- [ ] T043 [US3] Repair and fallback in `services/api/app/guardian/vision/judge.py`: one repair retry on invalid output, one retry on `chat-fallback` for errors, throttling or 60 s timeout; still failed: `GRD-JUDGE-01` INFO, verdict at most `refine`, judge `code_only` or `first_pass`
- [ ] T044 [US3] Integrate escalation (T016) into the engine with the resolved profile value `judgeEscalation` from 006 `campaign_profiles.yaml` (defaults from `JUDGE_ESCALATION_MODE`) and margin from the calibration file or `JUDGE_BORDERLINE_MARGIN`; record `borderline` and `escalated`
- [ ] T045 [US3] Agreement metric and cost capture: emit `jr_guardian_agreement` (first pass versus final pass or fail) and per-call usage in `services/api/app/guardian/telemetry.py`; extend `services/api/tests/live/test_guardian_live.py` with one enterprise escalation case

**Checkpoint**: Two-stage Guardian within cost targets.

---

## Phase 6: User Story 4 - Final gate on composed assets (Priority: P2)

**Goal**: Same engine on composed assets with OCR diff, disclaimers, post-processing checks, full rubric, safety mapping and one re-compose cycle.

**Independent Test**: Quickstart section 3 with a composed asset input on `dev`: stray token flagged, missing disclaimer fails its gate, Content Safety 2 gives `needs_review`, post-only verdict triggers exactly one re-compose.

- [ ] T046 [P] [US4] OCR composed variant in `services/api/app/guardian/checks/code/ocr.py`: align token runs to approved copy and required disclaimers with `rapidfuzz`; stray runs below `strayRatio` fail `SLP-C07`; missing disclaimer fails the rule id supplied with it (BLOCKER, `post`, composer) with the footer box region
- [ ] T047 [P] [US4] Layout code gates in `services/api/app/guardian/checks/code/layout.py`: legal text minimum px per channel and contrast at least 4.5:1 from layout records, numbers in OCR equal brief numbers (`REG-CLM-04`), QR decode for T&C gates (OpenCV `QRCodeDetector`), logo box present and inside safe margins, mapped through `guardian_gates.yaml`; channel gates (CH-xxx) through the rules hook channel checks when 008 provides them, otherwise reported `not_evaluated` with `GRD-GATE-01`
- [ ] T048 [P] [US4] Final-stage color and fidelity in `services/api/app/guardian/checks/code/{color_grade,fidelity}.py`: `SLP-C06` after grain, grade checks after post, structural fidelity with the grade recipe applied to the original and calibrated color tolerance
- [ ] T049 [P] [US4] Slop copy checks `SLP-T05` to `SLP-T08` in `services/api/app/guardian/checks/text/slop_text.py` (facts versus adjectives, register consistency, translationese judgment inside the vision call, 3-gram Jaccard against variants and the last 10 captions); reuse 006 copy-stage findings for the same copy version without duplicates
- [ ] T050 [US4] Final-stage safety in `services/api/app/guardian/safety.py`: use the composed-asset `safety` or analyze a JPEG copy; one retry; fail closed
- [ ] T051 [US4] `FinalGateImpl` in `services/api/app/guardian/hooks_impl.py`: validate each `composed-asset-input.v1`, evaluate per asset (concurrency 2), store per-asset verdicts with `attempt`, return the worst verdict, route `composer_recompose` only on the first attempt when post findings are open and no regenerate or `none` BLOCKER is open; empty input returns `not_evaluated`
- [ ] T052 [US4] Re-compose edge in `services/api/app/campaign/workflow.py`: `final_gate -> composer` when route is `composer_recompose` and `recomposeCount == 0`, then `composer -> final_gate`; increment count; update `services/api/tests/campaign/test_workflow_edges.py` (at most one cycle, no loop consumed)
- [ ] T053 [US4] Test `services/api/tests/guardian/test_final_gate.py` with fixture composed images and layout records: stray token, missing disclaimer, safety 2 and 4, post-only re-compose decision, not_evaluated on empty input

**Checkpoint**: Composed assets verified before approval (010).

---

## Phase 7: User Story 5 - Seller red-pen marks, Bahasa reasons and fidelity slider (Priority: P2)

**Goal**: Report API and the seller result overlay on mobile.

**Independent Test**: Quickstart section 3 steps 3 and 4 on a mid-range Android phone, plus the cross-tenant suite.

- [ ] T054 [US5] Report projection in `services/api/app/guardian/report.py` per data-model section 11 (ordered verdicts, statuses `open`, `fixed_in_post`, `resolved`, seller groups, fidelity block, audience message keys) and thin routes in `services/api/app/api/v1/guardian.py` (`GET /api/v1/runs/{runId}/guardian`, `GET /api/v1/runs/{runId}/guardian/evidence-link`) with ownership checks, `GUARDIAN_REPORT_UNAVAILABLE`, `GUARDIAN_EVIDENCE_NOT_FOUND`
- [ ] T055 [P] [US5] Server Actions `lib/actions/guardian/get-guardian-report.ts` and `lib/actions/guardian/get-evidence-link.ts` via `internalFetch`; types in `lib/types/guardian.ts` generated from contracts; demo reads allowed in `lib/demo/demo.config.ts`
- [ ] T056 [P] [US5] `components/guardian/red-pen-overlay.tsx` and `components/guardian/finding-note.tsx`: numbered outlines scaled to the rendered image, tap to highlight, accessible names, severity by icon and text, Fluent 2 pure flat, reduced motion; replaces the 006 `components/campaign/finding-overlay.tsx` usage
- [ ] T057 [P] [US5] `components/guardian/finding-groups.tsx` ("Sudah dirapikan otomatis", "Perlu dibuat ulang", "Perlu kamu cek"), BLOCKER not dismissible, "Detail" toggle revealing rule ids, scores, judges and versions, locale number formatting
- [ ] T058 [P] [US5] `components/guardian/fidelity-slider.tsx`: before/after slider (Radix Slider, keyboard operable) with original cutout and result crop via evidence links, lazy loading, outcome text, not-applicable state
- [ ] T059 [US5] Integrate into `app/(seller)/app/studio/runs/[id]/page.tsx` result section with loading, no-verdict and link-failure states
- [ ] T060 [US5] Cross-tenant tests `services/api/tests/tenancy/test_guardian_isolation.py`: tenant A cannot read tenant B's report, evidence links (including a valid ref of B with A's run id) or fingerprints; fingerprint reads never cross brands or tenants

**Checkpoint**: Sellers see and understand Guardian results.

---

## Phase 8: User Story 6 - Enterprise rule-by-rule report (Priority: P2)

**Goal**: Console Guardian report tab for Marketing and Compliance.

**Independent Test**: Quickstart section 3 step 5 as the bank Compliance member; other tenant gets not found.

- [ ] T061 [P] [US6] `components/guardian/{criteria-table,gates-table,findings-table,judge-badge,calibration-badge,evidence-viewer}.tsx` using `components/data/data-table-shell.tsx`: criteria rows (raw score, weight, weighted points, minimum met), gate results including delegated and not evaluated, findings filters (severity, method, gate, status) without reload, evidence viewer via links
- [ ] T062 [US6] Console page `app/(console)/console/studio/runs/[id]/guardian/page.tsx` (tab on the 006 run detail) listing verdicts in order with stage, loop, attempt, judge, route, versions; formal console messages
- [ ] T063 [US6] Role check for report read in `services/api/app/api/v1/guardian.py` (UMKM owner; enterprise marketing, designer, compliance, admin; demo) with a test in `services/api/tests/guardian/test_report_access.py`

**Checkpoint**: Compliance can review rule-level evidence.

---

## Phase 9: User Story 7 - Thresholds as data and day-1 calibration (Priority: P3)

**Goal**: Operator calibration procedure producing a reviewed calibration file and agreement report.

**Independent Test**: Quickstart section 4 on `dev`; the next run records the new calibration version.

- [ ] T064 [P] [US7] Calibration manifest format documented in `services/api/scripts/calibration_manifest.md` (image path under `platform/calibration/`, class, engine, fidelity pair ids, hard-gate labels, consent attestation)
- [ ] T065 [US7] `services/api/scripts/calibrate_guardian.py`: compute all code metrics, run first pass and final judge on the hard-gate subset, propose thresholds (Youden J or doc default when separation is poor), false pass and false fail, kappa per hard gate, first-pass versus final agreement per 2-point band, write `calibration-report.json` and `guardian_calibration.proposed.yaml`
- [ ] T066 [P] [US7] Test `services/api/tests/guardian/test_calibration.py`: engine override precedence, uncalibrated MINOR cap, schema validation of the proposed file on a tiny synthetic manifest (no Azure: vision stage skipped by flag)
- [ ] T067 [US7] Day-1 run on `dev` with the consented set (about 30 real, 30 generated, 20 fidelity pairs, 30 hard-gate labels), review, commit `services/api/config/guardian_calibration.yaml` with `status: calibrated` and a new version, and record results in `.agent/memory`

**Checkpoint**: Gates calibrated and auditable.

---

## Phase 10: Polish and Cross-Cutting Concerns

- [ ] T068 [P] Dashboard metrics in `services/api/app/guardian/telemetry.py`: `jr_guardian_slop_score`, `jr_guardian_first_pass_pass`, `jr_guardian_escalations`, `jr_guardian_rule_hits` (rule id, route), `jr_guardian_fidelity_pass` by engine and tier
- [ ] T069 [P] Extend the merge-only e2e `e2e/studio.spec.ts` (still 1 run) to assert a real `guardian.verdict` event and the red-pen overlay on the result
- [ ] T070 [P] Documentation: `.agent/docs/agents-and-tools.md` (Guardian engine, hooks, escalation), `.agent/docs/architecture.md` (final gate re-compose edge), `docs/architecture/overall-flow.md` diagram 4 note (post-fixable hard gates continue to vision; `always` means loop-ending evaluations), and `.agent/memory` session log
- [ ] T071 [P] Hallway test with 5 sellers on the seller result view (SC-007) and 2 enterprise reviewers on the report (SC-008, evidence found in under 30 s); record findings and copy fixes in `messages/{id,en}.json` and `.agent/memory`
- [ ] T072 Run quickstart sections 1 to 5 on `dev`, record results in `.agent/memory`, and run `scripts/check-no-em-dash.sh` plus `grep -rn $'\u2014' specs/ .specify/feature.json`

---

## Dependencies and Execution Order

- Setup (T001 to T009) before Foundational (T010 to T023).
- Foundational blocks all stories. T015 needs T012 to T014; T021 needs T013 to T020; T022 needs T021.
- US1 (T024 to T037) is the MVP; code checks T024 to T030 run in parallel; T033 needs T030 (crops); T035 needs T024 to T034; T036 needs T035.
- US2 (T038 to T041) and US3 (T042 to T045) extend US1 and can proceed in parallel after T035; T040 touches 006 files and should land before US4's T052.
- US4 (T046 to T053) depends on US1 and on the frozen composed-asset input; real composed assets arrive with 009, fixtures are used until then.
- US5 (T054 to T060) depends on US1 (verdicts stored); US6 (T061 to T063) depends on T054.
- US7 (T064 to T067) depends on US1 to US3 (all metrics and judges exist).
- Polish after the stories it touches; the e2e extension (T069) after US5.

## Parallel Example: User Story 1

```text
T024 palette.py | T025 color_grade.py | T026 ocr.py | T027 fidelity.py | T028 sameness.py | T029 composition.py + grounding.py | T030 people.py + skin.py | T032 rules_bridge.py
```

## Implementation Strategy

1. MVP: Setup, Foundational, US1 (in-loop verdicts with first pass) on `dev`; the 006 loop runs on real verdicts.
2. Add US2 (Slop gate, routing) and US3 (final judge) for the P1 demo story.
3. Add US4 once 009 publishes composed assets (fixtures first), then US5 and US6 screens.
4. Calibrate on day 1 (US7) as soon as the metrics exist; thresholds switch by file change only; polish last.

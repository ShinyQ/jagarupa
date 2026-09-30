# Tasks: Campaign Engine and Studio

**Input**: Design documents from `/specs/006-campaign-engine/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 005 merged (tenancy, run lifecycle, envelope, SSE proxy, credits and fair queue, G1 hook, `LibraryService`, `BrandService`, `ImageService`, engine picker component, `dev` deployments and blocklists from 002).

**Tests**: Mandatory per constitution XIII and II: contract tests (merged event schema and examples, campaign schemas, OpenAPI snapshot, flat lint, i18n parity) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: workflow edge truth table, progress event per node, shot spec validator table, composite-back pixel test, copy checker, N reduction, no tenant-type branch lint. Live checks run only against `dev` (manual dispatch and the merge happy path, 1 image run). No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US9 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration, copy and error codes.

- [x] T001 [P] Copy frozen contracts into the repo: `contracts/campaign/{campaign-brief.v1,structured-brief.v1,shot-spec.v1,guardian-verdict.v1,campaign-result.v1,campaign-replay.v1}.schema.json` and `contracts/campaign/examples/{campaign-brief.umkm,shot-spec.example,guardian-verdict.example}.json` from `specs/006-campaign-engine/contracts/`
- [x] T002 [P] Apply `specs/006-campaign-engine/contracts/run-event.campaign.patch.json` to `contracts/events/run-event.v1.schema.json` (8 enum entries, 8 if/then blocks in order, `$defs`) and add `contracts/events/examples/{agent.step,candidate.ready,pick.requested,pick.received,guardian.finding,guardian.verdict,loop.iteration,copy.ready,run.succeeded.campaign,guardrail.blocked.g3}.json`
- [x] T003 [P] Create `services/api/config/campaign_profile.yaml` (single profile from spec Assumptions: `loopCap: 2`, `nDefault`, qualities, `productRequired`, `maxProducts`, `languages`, `copyLimits`, `pickTimeoutS: 600`, `activeDeadlineS: 600`, `draftDeadlineS: 180`, `briefFields` visible and required sets) and `services/api/config/brief_catalog.yaml` (goals, occasions, promo types, field limits)
- [x] T004 [P] Create `services/api/config/context_pack_id.yaml` (settings, props, light, negative list per category from doc 20 technique 4), `services/api/config/reason_chips.yaml` (chip ids, label keys, weight effects per research R14) and `services/api/config/banned_phrases_copy.yaml` (seed EN and ID lists from doc 20 section 3)
- [x] T005 [P] Create `services/api/config/channel_packs.yaml` with the seed fields from research R16 (`channelId`, `labelKey`, `ratio`, `genRequest`, `safeZone`, `generationMode`, `version`) using doc 09 values
- [x] T006 [P] Add i18n keys to `messages/id.json` and `messages/en.json`: `studio.*` (form labels, helper text, goals, occasions, promo types, estimate bar, start, restore), `timeline.*` (agent step narration per agent and status, progress steps, waiting, reconnect, loop "Putaran {n} dari {cap}", engine switch, refunds, replay label "Putar ulang"), `contactSheet.*`, `chips.*`, `findings.*` placeholders, `copy.*`, `replays.*`, `errors.<CODE>` for every code in `specs/006-campaign-engine/contracts/error-codes.md`; Bahasa written natively, casual seller variants
- [x] T007 Add the error codes from `specs/006-campaign-engine/contracts/error-codes.md` to `services/api/app/core/errors.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Models, profile, hooks, events, workflow skeleton, agents, storage, run kind, G3 middleware, telemetry, contract and isolation harness. Blocks every user story.

- [x] T008 [P] Contract test `services/api/tests/contract/test_campaign_schemas.py`: all 006 schemas are valid 2020-12, examples validate, merged event schema (001 + 003 + 004 + 005 + 006 patches) accepts every example in `contracts/events/examples/` and rejects a wrong payload per new type, no `anyOf`, `oneOf`, `allOf`
- [x] T009 [P] Extend `scripts/lint-mcp-schemas.mjs` to lint `contracts/campaign/*.json` and `scripts/check-i18n.mjs` to require `errors.<CODE>` for every 006 code, `chips.*` for every chip in `reason_chips.yaml`, `timeline.agent.<agent>.<status>` for every agent and status in the event patch
- [x] T010 [P] Pydantic models in `services/api/app/campaign/models.py` (CampaignBrief, StructuredBrief, ShotSpec, ReferenceSet, Candidate, CompositeRecord, GuardianVerdict, Finding, CopyPack, CampaignResult, CampaignReplay) with a contract test in `services/api/tests/contract/test_campaign_models.py` asserting `model_json_schema()` compatibility with `contracts/campaign/*.json`
- [x] T011 [P] `services/api/app/campaign/profile.py`: build `CampaignProfile` from `campaign_profile.yaml` plus the resolved rubric (`refine.max_loops` may lower `loopCap`, never above 2); plus a lint test `services/api/tests/campaign/test_no_tier_branch.py` failing on any `tier` identifier under `services/api/app/campaign/`
- [x] T012 [P] Hook protocols and defaults in `services/api/app/campaign/hooks/{base,brand_knowledge,rules,guardian,composer,final_gate,save_approval}.py` with `hooks.register(name, impl)`; defaults per contracts/README.md (Guardian `not_evaluated`, Composer pending, save stores `pending_approval`, rules uses `jr-brand-banned` plus seed lists, brand knowledge calls `BrandService.resolve` and `product_regulated`)
- [x] T013 [P] Event mapping in `services/api/app/campaign/events.py`: `CampaignProgress` item to event type and data (8 new types plus `run.progress` steps and non-terminal `guardrail.blocked` G3) via the 001 event writer; no prompts, free text or URLs
- [x] T014 [P] Agents in `services/api/app/campaign/agents.py`: `FoundryChatClient` for `chat` (effort from `CHAT_REASONING_EFFORT`) and `chat-fallback` (`FALLBACK_REASONING_EFFORT`), structured output, one repair turn on invalid output, fallback on 429, 5xx or 60 s timeout, `degraded` flag, text usage entries to `usage_ledger`; startup guard raising `MODEL_POLICY_VIOLATION` for Sol above `high`, any `max`, any Astra deployment
- [x] T015 [P] Repository and storage in `services/api/app/campaign/repository.py` and `services/api/app/campaign/storage.py`: candidate, copy, result, brand snapshot, replay and preset preference docs keyed `/tenantId` first (etag on preferences); candidate blobs via the 001 path helper under `assets/.../runs/<runId>/candidates/`; 15-minute read links after ownership check
- [x] T016 [P] Pick gate in `services/api/app/campaign/pick_gate.py`: per-run awaitable with expiry registered in the 001 run registry, capacity release and fair-queue re-entry hooks, cleared on terminal state
- [x] T017 Workflow builder in `services/api/app/campaign/workflow.py`: `build_workflow(deps)` per run with the 13 executors (stubs raising NotImplemented where later tasks fill logic), `output_from=[save]`, `intermediate_output_from="all_other"`, `max_iterations=40`, loop conditions `needs_refine` and `finished` on the message; plus `services/api/tests/campaign/test_workflow_edges.py` (truth table over verdicts, fix routes, loop and cap: exactly one edge true) and `services/api/tests/campaign/test_progress_per_node.py` (stub executors emit at least one event per node, all valid against the merged schema)
- [x] T018 Run kind `campaign` skeleton in `services/api/app/runs/kinds/campaign.py`: build workflow, iterate the stream, map progress to events, active-time accounting for the deadline (excludes queue, quota and pick waits), terminal event with `campaign-result.v1` result, credits settle through 001
- [x] T019 Admission core in `services/api/app/campaign/admission.py`: brief schema validation (FR-001, FR-005), brand resolved (`BRAND_KIT_NONE`), product readiness and count against the profile (`PRODUCT_NOT_READY`, `PRODUCT_NOT_ALLOWED`), regulated display validity (`REGULATED_DISPLAY_INVALID`), engine resolution and estimate (`ESTIMATE_UNAVAILABLE`), then the 001 order G1 > reserve > queue
- [x] T020 [P] Cross-tenant negative suite `services/api/tests/tenancy/test_campaign_isolation.py`: tenant B cannot read options-derived product data, estimate or precheck with A's asset ids, get A's campaign detail, candidate links, pick, chips, pin or replay A's runs (all 404), and events of A's run are not streamable by B
- [x] T021 [P] Web types in `lib/types/campaign.ts` generated from the OpenAPI fragment and event schemas; Server Actions skeleton in `lib/actions/campaign/{options,estimate,precheck,start,detail,pick,chips,replays}.ts` via `internalFetch`; extend `lib/demo/demo.config.ts` allowlist with campaign start, cancel, pick, estimate, precheck and replay start (not pins, not chips)
- [x] T022 Thin routes in `services/api/app/api/v1/campaigns.py` for every path in `specs/006-campaign-engine/contracts/openapi.campaign.yaml` and extend `createRun` kinds; regenerate `contracts/openapi/api.snapshot.json` and make the 001 snapshot diff test pass
- [x] T023 [P] G3 middleware in `services/api/app/guardrails/tool_output.py` (schema validation, `text:shieldPrompt` documents chunked, delimiters, drop and continue, non-terminal `guardrail.blocked` G3, audit safety event) exposed as function middleware plus `screen_documents()` and used by the brand knowledge (T028, including optional UMKM playbook citations) and references (T029) paths, per-agent tool allowlist, with `services/api/tests/campaign/test_g3_middleware.py` (attack fixture dropped, run continues)
- [x] T024 [P] Telemetry in `services/api/app/campaign/telemetry.py`: `jr.campaign.<node>` spans with `jagarupa.tenant`, `run`, `engine`, `loop`, `verdict`, `cost`, deployment and effort attributes; `enable_instrumentation(enable_sensitive_data=False)`; redaction test asserting no brief text in span attributes

**Checkpoint**: Contracts enforced, workflow skeleton streams valid events, isolation harness green.

---

## Phase 3: User Story 1 - UMKM seller creates a campaign and gets a checked result (Priority: P1) MVP

**Goal**: Bu Sari fills the structured brief, starts, sees the contact sheet, picks, and gets a composited base image with Bahasa copy.

**Independent Test**: Quickstart section 3 on `dev` with the demo UMKM tenant.

- [x] T025 [P] [US1] Options endpoint logic in `services/api/app/campaign/options.py`: profile fields, catalogs, channels from `channel_packs.yaml`, products from `LibraryService` with cutout readiness and regulated toggles from `BrandService.product_regulated`, brand presets with default, chips, N default, loop cap
- [x] T026 [P] [US1] Render plan and estimate in `services/api/app/campaign/plan.py`: masters per research R4, drafts N, final, refines up to cap, priced via `ImageService.estimate`; `skipsGeneration` when all channels are non-generative
- [x] T027 [P] [US1] Brief executor `services/api/app/campaign/executors/brief.py`: structured brief v1 from the form with the Brief agent, verbatim facts, risks list, `BRIEF_AGENT_FAILED` on final failure
- [x] T028 [P] [US1] Brand knowledge executor `services/api/app/campaign/executors/brand_knowledge.py`: call the hook (UMKM kit from Cosmos; optional cited UMKM playbook guidance when 008 registers it), screen playbook citations with G3 (T023) before they reach the Art Director and Copywriter, write the brand snapshot doc, emit agent steps
- [x] T029 [P] [US1] References executor `services/api/app/campaign/executors/references.py`: product cutout first, up to 2 style references (approved assets else best on-brand library photos), store and prop photos when requested, exclusions per FR-023, truncation by engine max refs, recorded per candidate
- [x] T030 [P] [US1] Art Director executor `services/api/app/campaign/executors/art_director.py`: N shot specs via the agent with brand presets and rotation (default preset first), validated by `shot_spec.py`, prompt rendered by code
- [x] T031 [P] [US1] Shot spec validator and renderer in `services/api/app/campaign/shot_spec.py` (context pack, negative list, text requests, person names, preset membership, distinct specs for N, fixed-order template with constant constraint suffix, prompt hash) with `services/api/tests/campaign/test_shot_spec.py` table test
- [x] T032 [US1] Image executor `services/api/app/campaign/executors/image.py`: capability-aware path (edit with canvas and mask, edit with refs, generate) through `ImageService.render` only, stage `draft` for N candidates and `final` for refine, draft-stage deadline 3 minutes
- [x] T033 [US1] Composite-back in `services/api/app/campaign/composite.py` and executor `services/api/app/campaign/executors/composite.py` (canvas and mask build, paste original cutout, feathered alpha with eroded core, keep model shadow, Reinhard edge ring match capped, record parameters) with `services/api/tests/campaign/test_composite.py` asserting core product pixels equal the cutout
- [x] T034 [US1] Pick executor `services/api/app/campaign/executors/pick.py` plus pick endpoint logic: `pick.requested` with expiry, wait on the pick gate, accept once from a `runs.start` user of the tenant, the owner or a demo session (`PICK_NOT_AWAITED` otherwise), auto-pick rule on expiry, skip when N = 1, `pick.received`
- [x] T035 [US1] Refine-final executor `services/api/app/campaign/executors/refine_final.py`: final-quality render using the picked draft and product canvas as references, composite-back again, `candidate.ready` stage `final`
- [x] T036 [US1] Guardian, composer, final gate and save executors in `services/api/app/campaign/executors/{guardian,composer,final_gate,save}.py` calling hooks (defaults until 007, 009, 010), result doc and audit record per FR-058
- [x] T037 [US1] Copywriter executor minimal in `services/api/app/campaign/executors/copywriter.py`: Bahasa copy pack in the brand register with placeholders, `copy.ready`
- [x] T038 [P] [US1] Seller Studio brief form `app/(seller)/app/studio/page.tsx` with `components/campaign/{brief-form-umkm,product-picker,channel-picker,claims-field,regulated-toggles,preset-picker,estimate-bar}.tsx` using the 005 engine picker; no free prompt field; start disabled without estimate
- [x] T039 [P] [US1] Seller run page `app/(seller)/app/studio/runs/[id]/page.tsx` with `components/campaign/{run-timeline,contact-sheet,result-view,copy-card}.tsx` and a renderer registry keyed by event type using `lib/hooks/use-run-events.ts`
- [x] T040 [US1] Seller navigation entry "Buat Promo" in `lib/nav/` and "Buat ulang dari brief ini" (FR-007) on the result view prefilling the form with `fromRunId`
- [x] T041 [US1] Live test `services/api/tests/live/test_campaign_live.py` (manual dispatch on `dev`): 1 UMKM run, pick submitted, asserts succeeded result, composite records, no logo references, schema-valid events, one reserve and one settle

**Checkpoint**: UMKM happy path works end to end on `dev`.

---

## Phase 4: User Story 2 - Input gate and admission refusals in Bahasa (Priority: P1)

**Goal**: Unsafe, must-refuse and unaffordable briefs are refused before any model call with actionable Bahasa messages.

**Independent Test**: Quickstart section 2 plus the must-refuse golden briefs.

- [x] T042 [P] [US2] Real G1 in `services/api/app/guardrails/input_gate.py`: Prompt Shields `text:shieldPrompt`, `text:analyze` with `jr-id-terms` and `jr-brand-banned`, name check list `services/api/config/g1_names.yaml`, 3 s timeout, fail closed, reason codes per research R8, decision recorded
- [x] T043 [P] [US2] Rules pre-check wiring in `services/api/app/campaign/admission.py` and precheck endpoint: BLOCKER refuses (`CLAIM_BLOCKED`), MAJOR requires `confirmedMajorRuleIds` (`CLAIM_CONFIRMATION_REQUIRED`), confirmations stored on the run
- [x] T044 [P] [US2] Studio refusal UI in `components/campaign/claims-field.tsx` and `components/campaign/refusal-banner.tsx`: inline pre-check findings with fix hints, MAJOR confirm checkbox, refusal banner naming the field, 402 credits message with available and required
- [x] T045 [US2] Test `services/api/tests/campaign/test_admission_refusals.py`: golden must-refuse briefs (fake returns, fake halal, cure claim) refused with no run, no reservation and no model call (agents and image service fixtures assert zero calls); G1 error yields `G1_UNAVAILABLE`

**Checkpoint**: Must-refuse 100% at admission.

---

## Phase 5: User Story 3 - Library-first, validated shot spec and real product composite (Priority: P1)

**Goal**: Every candidate is built from the tenant's library with a validated shot spec and composited back from the original product.

**Independent Test**: Run with the default engine and with a generate-only engine; inspect candidate lineage.

- [x] T046 [P] [US3] Capability paths: extend `services/api/app/campaign/executors/image.py` for edit without mask (references only, cutout first) and generate-only (reserved zones, product placed in code) and record `path` per candidate
- [x] T047 [P] [US3] Code contact shadow for generate-only scenes and edge color match cap in `services/api/app/campaign/composite.py` (shadow along the shot spec light direction, 30 to 50% opacity) with a case added to `services/api/tests/campaign/test_composite.py`
- [x] T048 [P] [US3] Non-generative channel routing in `services/api/app/campaign/plan.py` and `services/api/app/campaign/workflow.py`: `real_photo_only` and `cutout_on_white` outputs bypass image, pick and loop nodes and go to the Composer hook with the real photo or cutout; 0 image credits when all channels are non-generative
- [x] T049 [US3] Reference timeline rendering in `components/campaign/references-step.tsx` (thumbnails of used library assets with roles, "foto produk kamu", no logo) and snapshot rule for deleted assets between loops in `services/api/app/campaign/executors/references.py`

Removed by descope (2026-09-30): T050 (scene-only path for runs without a product).

**Checkpoint**: Fidelity path complete across engine capabilities.

---

## Phase 6: User Story 4 - Guardian loop with cap, fix-in-post and best candidate (Priority: P1)

**Goal**: Bounded, explainable loop routed by the Guardian hook verdict.

**Independent Test**: Register a test Guardian implementation that always returns regenerate findings; verify 2 loops (UMKM) and a `needs_review` result with the best candidate.

- [x] T051 [US4] Loop routing in `services/api/app/campaign/executors/guardian.py`: route per FR-044, `guardian.verdict` and `guardian.finding` events, post fixes queued for the Composer hook, `loop.iteration` on regenerate, findings passed to the Art Director with shot spec fields to change
- [x] T052 [US4] Art Director refine handler in `services/api/app/campaign/executors/art_director.py` and validator rule in `services/api/app/campaign/shot_spec.py` confirming targeted fields changed (`changedFromPrevious`)
- [x] T053 [US4] Best candidate selection and exhaustion in `services/api/app/campaign/executors/guardian.py` (highest score, earliest on ties, unscored last, outcome `needs_review`), and `not_evaluated` handling (no loop, `needs_review`)
- [x] T054 [US4] Content-filter retry in `services/api/app/campaign/executors/image.py`: one sanitized retry counted as a loop, second block ends the candidate as blocked, `NO_CANDIDATES` when none remain
- [x] T055 [P] [US4] Findings overlay and loop indicator in `components/campaign/{finding-overlay,loop-indicator,findings-list}.tsx` (outlined regions, short Bahasa notes from `findings.<ruleId>` keys, severity labels, "Putaran n dari cap")
- [x] T056 [US4] Test `services/api/tests/campaign/test_loop_routing.py` with a registered test Guardian (regenerate always, post only, pass at loop 1, not_evaluated): loop counts, routes, outcomes and events match; cap 2 from the profile fixture

**Checkpoint**: Loop correct and honest (cap 2).

---

## Phase 7: User Story 5 - Live timeline with reconnect, cancellation and failure refund (Priority: P2)

**Goal**: Robust timeline on mobile and desktop layouts, cancel and clear failures.

**Independent Test**: Quickstart section 4.

- [x] T057 [P] [US5] Timeline renderers for all event types in `components/campaign/run-timeline/*` (agent steps, references, partial images, candidates, pick, findings, verdicts, loops, engine switched, waiting quota, copy ready, terminal with estimate versus actual, G3 notice "Satu sumber diabaikan demi keamanan") with restrained motion and reduced-motion support
- [x] T058 [P] [US5] Reconnect and reload behavior in `components/campaign/run-timeline/connection-status.tsx` using `use-run-events` (dedupe by seq, "Menyambung ulang", rebuild from seq 0) and expired-events fallback to `getCampaignRun` summary
- [x] T059 [US5] Cancellation in `services/api/app/runs/kinds/campaign.py`: stop scheduling new model and image calls within 5 s, discard in-flight outputs, release pick gate, settle completed operations and refund the rest; `components/campaign/cancel-dialog.tsx`
- [x] T060 [US5] Failure handling in `services/api/app/runs/kinds/campaign.py`: coded terminal failures per FR-064, partial outcome per FR-065, deadline per FR-017 (`RUN_DEADLINE_EXCEEDED`), refund display "Kredit dikembalikan" in `components/campaign/result-view.tsx`
- [x] T061 [P] [US5] Desktop two-pane layout for the seller run page `app/(seller)/app/studio/runs/[id]/page.tsx` (timeline left, candidate with findings and rule ids right) reusing renderers
- [x] T062 [US5] Test `services/api/tests/campaign/test_cancel_and_deadline.py`: cancel during draft stage and during pick wait (no further calls, correct ledger entries), deadline with and without a composited candidate

**Checkpoint**: Timeline survives disconnects; cancel and failures reconcile credits.

---

## Phase 8: User Story 6 - Pick 1 of N with reason chips (Priority: P2)

**Goal**: Quota-aware N and chips that tune preset rotation.

**Independent Test**: Run with N = 4, tag chips, pick; verify stored chips and updated weights; lower balance and verify N drops.

- [x] T063 [P] [US6] Quota-aware N in `services/api/app/campaign/plan.py` (`choose_n` per research R3 using the 005 limiter snapshot, engine caps and available credits) with `services/api/tests/campaign/test_choose_n.py`
- [x] T064 [P] [US6] Preferences in `services/api/app/campaign/preferences.py`: chip storage and bounded weight update (research R14, 10% floor, default preset first), used by the Art Director rotation; chips endpoint (refused for demo sessions and replays)
- [x] T065 [US6] Contact sheet full UX in `components/campaign/contact-sheet.tsx` and `components/campaign/reason-chips.tsx`: full-screen candidate view, preset labels, chips on any candidate, "Pilih ini", "Hemat kuota: n pilihan" notice, countdown to auto-pick, duplicate pick conflict message

**Checkpoint**: Taste signal captured and applied.

---

## Phase 9: User Story 7 - Native Bahasa copy with register presets and banned phrases (Priority: P2)

**Goal**: Copy that sounds like the seller and never contains slop phrases or invented regulated values.

**Independent Test**: 10 UMKM golden briefs; copy checks all pass.

- [x] T066 [P] [US7] Copy checks in `services/api/app/campaign/copy_checks.py` (banned phrases from rules hook or seed, brand banned terms, em dash, exclamations, word limits, emoji budget, facts present, sapaan) with `services/api/tests/campaign/test_copy_checks.py`
- [x] T067 [US7] Copywriter completion in `services/api/app/campaign/executors/copywriter.py`: one rewrite with violations then flag, EN derived from final Bahasa when requested, placeholders only for prices and registration numbers, disclaimers from `RulesHook.copy_checks` attached as exact strings, copy findings emitted with stage `copy`
- [x] T068 [P] [US7] Copy card UI in `components/campaign/copy-card.tsx`: ID and EN tabs, flagged phrase highlight, disclaimers shown separately, copy-to-clipboard

**Checkpoint**: Copy meets SC-009 on the golden set.

---

## Phase 10: User Story 8 (removed by descope 2026-09-30)

Removed by descope (2026-09-30): T069 (enterprise brief form), T070 (enterprise citations pass-through; optional UMKM playbook citations are handled in T028), T071 (Compliance-only role checks).

---

## Phase 11: User Story 9 - Cached run replay (Priority: P3)

**Goal**: Pinned runs replay as a labeled, zero-cost demo fallback.

**Independent Test**: Quickstart section 6.

- [x] T072 [P] [US9] Pin and unpin in `services/api/app/campaign/replay.py`: copy events with offsets and result into `campaign_replay` chunks (limit 5, `REPLAY_PIN_LIMIT`, `REPLAY_SOURCE_INVALID`), pinned markers on referenced blobs, tenant owner only, refused for demo
- [x] T073 [US9] Run kind `campaign_replay` in `services/api/app/runs/kinds/campaign_replay.py`: 0 credits, no hooks or model calls, re-emit events with compressed timing (at most 90 s), result `replay: true`, pick, chips and approval refused (`REPLAY_ACTION_UNAVAILABLE`)
- [x] T074 [P] [US9] Replays page `app/(seller)/app/studio/replays/page.tsx` plus `components/campaign/replay-badge.tsx` ("Putar ulang" on timeline, sheet and result) and "Simpan sebagai putar ulang" on the result view
- [x] T075 [US9] Test `services/api/tests/campaign/test_replay.py`: pin limit, replay emits identical type sequence with schema-valid events, 0 ledger entries, no agent or image calls

**Checkpoint**: Demo fallback ready.

---

## Phase 12: Polish and Cross-Cutting Concerns

- [x] T076 [P] Operator golden runner `services/api/scripts/golden_campaigns.py` (20 UMKM briefs including must-refuse in `services/api/config/golden_briefs.yaml`, JSON report)
- [x] T077 [P] Merge-only e2e `e2e/studio.spec.ts` against `dev`: demo login, fill brief, start one campaign run, pick, see result (quota-safe, 1 run); wire into the existing main and manual e2e workflow
- [x] T078 [P] Documentation: update `.agent/docs/architecture.md`, `.agent/docs/agents-and-tools.md` (workflow, hooks, events), `docs/architecture/overall-flow.md` note on pick stage in diagram 3, and `.agent/memory` session log
- [ ] T079 Run quickstart sections 1 to 7 on `dev`, record results in `.agent/memory`, and run `scripts/check-no-em-dash.sh` plus `grep -rn $'\u2014' specs/ .specify/feature.json`

---

## Dependencies and Execution Order

- Setup (T001 to T007) before Foundational (T008 to T024).
- Foundational blocks all stories. T017 needs T010, T012, T013; T018 needs T016, T017; T019 needs T011; T022 needs T021.
- US1 (T025 to T041) is the MVP; US2 (T042 to T045), US3 (T046 to T049) and US4 (T051 to T056) are P1 and extend US1 executors; US3 and US4 can proceed in parallel after T032 to T036.
- US5 to US7 depend on US1 (US8 removed); US6 T064 feeds T030 rotation; US7 T067 extends T037.
- US9 depends on US1 and US5 (events and result).
- G3 middleware (T023) and telemetry (T024) are foundational because constitution X and XI apply to every run; the e2e (T077) lands after US1 and US5.

## Parallel Example: User Story 1

```text
T025 options.py | T026 plan.py | T027 brief.py | T028 brand_knowledge.py | T029 references.py | T030 art_director.py | T031 shot_spec.py | T038 seller brief form | T039 seller run page
```

## Implementation Strategy

1. MVP: Setup, Foundational, US1 (default hooks) and US2 (must-refuse), then demo on `dev`.
2. Add US3 and US4 (fidelity paths, loop) once 007 publishes its first Guardian implementation, using the frozen verdict contract.
3. Add US5 to US7, then US9 replay before the demo rehearsal; polish last.

---

## Phase 13: Convergence

- [x] T080 Validate shot spec placement against the product cutout's camera angle in `services/api/app/campaign/shot_spec.py` (derive the cutout angle from the 003 asset record or verbalization tags, pass it from `services/api/app/campaign/executors/art_director.py`, reject incompatible `camera.angle` and `subject.placement` combinations with a coded violation and one repair) and add rows to `services/api/tests/campaign/test_shot_spec.py` per FR-026 (partial)
- [x] T081 Attach the G3 `function_middleware` with an explicit per-agent tool allowlist (Brief, Art Director, Copywriter; empty unless a tool is registered) to every agent built in `services/api/app/campaign/agents.py` and `services/api/app/services.py`, with a test that an Art Director call to a copy tool is refused, per FR-049 (partial)
- [x] T082 Source the campaign run per-tenant concurrency from `services/api/config/campaign_profile.yaml` (new `maxActiveRuns` field on `CampaignProfile` in `services/api/app/campaign/profile.py`) and apply it at enqueue in `services/api/app/campaign/admission.py` instead of relying only on the tenant plan's `max_active_runs`, per FR-012 (partial)

---

## Phase 14: Convergence

- [x] T083 Write the in-file AI provenance marker (IPTC `DigitalSourceType = trainedAlgorithmicMedia` XMP, reusing `app.images.provenance.encode_working_copy` or its `XMP_PACKET`) on every composited candidate PNG produced by `composite_back` in `services/api/app/campaign/composite.py` (today `_png` re-encodes without it, so the marker 005 put on the raw generation is stripped and only the blob metadata `aigenerated` remains), and add a case to `services/api/tests/campaign/test_composite.py` asserting the output PNG carries the XMP packet, per FR-036 (partial)

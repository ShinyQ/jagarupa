# Tasks: Rules Packs and Compliance Engine

**Input**: Design documents from `/specs/008-rules-packs-compliance/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 007 merged (tenancy and roles, audit, error envelope, i18n, demo policy, `dev` deployments and Content Safety blocklists with the 002 postprovision extension point, library consent tags from 003, resolved Brand with category, banned terms, pack references and regulated profile from 004, brief v1, rules hook, pre-check operation, copy document and admission from 006, gate evaluator catalog, text bridge and vision judges from 007; AI Search in Sweden Central, `kb-model`, `embed`, Foundry project and `jr-guardrail` from 002). UMKM only (constitution v2.0.0): no tier, bank packs or countersign.

**Tests**: Mandatory per constitution XIII and II: contract tests (all 008 schemas and examples, every pack file against the pack schema and evaluator catalog, catalog equality, merged brief and event schemas, OpenAPI snapshot, flat lint, blocklist section drift, i18n parity) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: must-refuse and benign fixture suites, UL-01 and registration text strings, halal date matrix, resolution and tighten-only, no-tier lint, UMKM gate coverage, playbook parsers on recorded fixtures (citations, degraded, direct mode). Live checks run only against `dev` (manual dispatch) and through the unchanged 1-run merge e2e. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 and US3 to US8 from spec.md (US2 removed by descope)

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, infra in `infra/` (including `infra/data/playbook/`), e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, storage, error codes and message skeletons.

- [x] T001 [P] Copy `rules-pack.v1`, `rules-evaluators.v1`, `rule-finding.v1`, `resolved-rules.v1`, `copy-rules.v1`, `rule-confirmation.v1`, `rules-llm-judgment.v1`, `playbook-guidance.v1`, `playbook-ask-request.v1`, `playbook-ask-event.v1` schemas and `examples/*.json` from `specs/008-rules-packs-compliance/contracts/` to `contracts/rules/`
- [x] T002 [P] Apply `contracts/campaign-brief.v1.patch.json` to `contracts/campaign/campaign-brief.v1.schema.json` (majorConfirmations) and add `contracts/campaign/examples/campaign-brief.major-confirmation.json`
- [x] T003 [P] Apply `contracts/run-event.rules.patch.json` to `contracts/events/run-event.v1.schema.json`, add `contracts/events/examples/rules.resolved.json`, and merge `openapi.rules.yaml` (including the extended `PrecheckResultV8` and `askPlaybook`) into `contracts/openapi/api.snapshot.json`
- [x] T004 [P] Add container `rules_packs` (HPK `/tenantId,/id`, no TTL) to `infra/modules/app/cosmos.bicep` and the container list in `docs/deployment/00-conventions.md` and `infra/tools/check_conventions.py`
- [x] T005 [P] Add 008 error codes (`RULES_UNAVAILABLE`, `RULE_NOT_OVERRIDABLE`, `CONFIRMATION_REASON_INVALID`, `FINDING_NOT_OPEN`, `PACK_NOT_FOUND`, `ASK_INPUT_BLOCKED`, `ASK_RATE_LIMITED`, `ASK_UNAVAILABLE`, `ASK_TIMEOUT`) to `services/api/app/core/errors.py` and `errors.*` in `messages/{id,en}.json`
- [x] T006 [P] Add generic UI messages `rules.advice`, `rules.groups.*`, `rules.warnings.*`, `rules.confirm.*`, `rules.views.*` and `playbook.*` (panel, "Panduan JagaRupa", "mode langsung", "Tanpa rujukan", "Panduan aturan tidak tersedia") to `messages/id.json` and `messages/en.json` (rule explanations live in packs, not message files)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Pack models, validation, store, resolution, snapshot and hook wiring used by every story.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T008 Pydantic models in `services/api/app/rules/models.py` for Pack, Rule, RuleExtension, Lexicon, Disclaimer, Finding, ResolvedRuleSet, CopyRules, RuleResult, VisionRule, Confirmation, LlmJudgment (JSON Schema compatible with `contracts/rules/`)
- [x] T009 Pack validation in `services/api/app/rules/validate.py`: schema, per-evaluator params via `$defs[evaluator]` and `secondaryParams`, unique ids, source ids, dates ordered, binding rules per layer (global, category, tenant, brand), tighten-only for `ruleExtensions`, id registry (packs, 007 Guardian and Slop ids, CH ids), blocklist-flagged lexicons unconditional, em dash rejection
- [x] T010 [P] Contract tests `services/api/tests/contract/test_rules_contracts.py`: all 008 schemas and examples (including playbook guidance, ask request and ask events), flat lint, strict structured-output lint for `rules-llm-judgment.v1`, merged brief and event examples 001 to 008, OpenAPI snapshot diff, pydantic model compatibility
- [x] T011 Pack store in `services/api/app/rules/store.py`: read latest and specific versions from `rules_packs` with managed identity, `_meta.publishSeq` poll every 60 s, in-memory cache, `_platform` partition never derived from a session; startup load failure sets the hook to refuse admissions with `RULES_UNAVAILABLE`
- [x] T012 Publish script `services/api/scripts/publish_rules_packs.py`: validate all packs (T009), dry-run diff vs published, immutable writes with fingerprint and metadata, `RULES_PACK_VERSION_EXISTS` and `RULES_PACK_VERSION_NOT_INCREASING`, `publishSeq` bump, `--write-blocklists` generated section in `infra/data/blocklists/jr-id-terms.txt`, then `jrhooks.blocklists.sync()`; plus `infra/hooks/postprovision.d/50_rules_packs.py` calling it
- [x] T013 [P] Selection config `services/api/rules_packs/selection.yaml` and loader `services/api/app/rules/selection.py` (global, categories mirroring 004 `category_packs.yaml`, channel pass-through; no tier or sector keys) with a test that the category mapping agrees with 004
- [x] T014 Resolution in `services/api/app/rules/resolve.py`: latest effective version per pack, merge order global > category > tenant > brand, tighten-only extensions (weakening ignored with warning), 004 banned terms merged per group, rule date status and notice windows (Asia/Jakarta), unresolved channel and missing packs kept with `RUL-PACK-01`, lagging references, fingerprint, cache
- [x] T015 Test `services/api/tests/rules/test_resolve.py`: layer order, tighten-only acceptance and rejection, latest effective version, lagging flag, unresolved pass-through, date status, deterministic fingerprint, 004 placeholders resolve `resolved: true`
- [x] T016 [P] Normalization and derived flags: `services/api/app/rules/normalize.py` (profiles `none`, `basic`, `slang_id` from `rules_packs/_normalization.yaml`, offset maps) and `services/api/app/rules/flags.py` (brief flags per data-model section 7)
- [x] T017 Findings utilities `services/api/app/rules/findings.py`: fingerprints, message keys, severity cap and notice mapping, conversion to 006 `PrecheckFinding` and 007 guardian finding shapes
- [x] T018 Evaluator registry `services/api/app/rules/evaluators/registry.py` and engine skeleton `services/api/app/rules/engine.py` (stage filter, deterministic phase, rule results for every resolved rule, delegated and vision rule outputs); contract test that every evaluator id in the catalog has an implementation
- [x] T019 Hook wiring: additive protocol methods with safe defaults in `services/api/app/campaign/hooks/rules.py` (`resolve`, `text_checks`, `vision_rules`, `generation_constraints`, `channel_checks`); `RulesHookImpl` in `services/api/app/rules/hook_impl.py` registered at api startup replacing the 006 default
- [x] T020 Run snapshot: write `run_rules_snapshot` in the 006 brand-context step (`services/api/app/campaign/workflow.py` via the hook), emit `rules.resolved`, add `packVersions` and `rulesFingerprint` to admission records and audit (`services/api/app/campaign/admission.py`), and update the 004 resolve (`services/api/app/brand/service.py`) so non-channel pack references report `resolved: true` with the version used (FR-017)
- [x] T021 [P] No-tier lint `services/api/tests/rules/test_no_tier.py` (no tier field, enum value, selection key or code branch in `app/rules/`, `rules_packs/` or the 008 JSON Schemas) and em dash check over `services/api/rules_packs/` and `infra/data/playbook/`
- [x] T022 [P] Telemetry `services/api/app/rules/telemetry.py`: `jr.rules.*` and `jr.playbook.*` spans with `jagarupa.*` attributes (no text, no tier) and metrics `jr_rules_findings_total`, `jr_playbook_ask_total`

**Checkpoint**: Packs publish, resolve and snapshot; hook registered; contracts green.

---

## Phase 3: User Story 1 - UMKM pre-check and must-refuse (Priority: P1) MVP

**Goal**: Deterministic pre-check of UMKM briefs with explainable findings; BLOCKER refuses, MAJOR needs a reason, MINOR warns.

**Independent Test**: Must-refuse and benign UMKM fixtures through `POST /api/v1/campaigns/precheck` and admission on the UMKM demo tenant (spec US1).

- [x] T023 [P] [US1] Lexicon evaluator `services/api/app/rules/evaluators/lexicon.py`: word boundaries, terms and per-token patterns, exceptions masking, `unless` conditions (`promo_matches_free_offer`, `valid_halal_certificate`), suggestions, offsets
- [x] T024 [P] [US1] Brief comparison evaluator `services/api/app/rules/evaluators/brief_compare.py` (numbers, discounts, prices, periods vs typed brief values with expected and found)
- [x] T025 [P] [US1] Profile evaluators `services/api/app/rules/evaluators/profile_halal.py` (mark and wording require valid certificate, expiring notice) and `profile_registration.py` (display type on file, number matches, never BPOM when PIRT only) using the 004 resolved regulated summary on the check date
- [x] T026 [US1] Author UMKM packs from `contracts/pack-catalog.md`: `services/api/rules_packs/global/{uupk-id,epi-id,pdp-id,ai-disclosure,umkm-id}@1.yaml` (marketplace and brand rules plus `UL-01` in `ai-disclosure`), `category/{food-id,beverage-id,cosmetics-id,fashion-id,craft-id,general-id}@1.yaml`, `reg/{halal-id,bpom-food-id,bpom-cos-id}@1.yaml` and `seed/tenants/t-umkm-busari@1.yaml` (lexicons incl. `bikin langsing`, `menyembuhkan`, `100% halal`; sources; reasons; seller explanations in Bahasa and English; all `verified: false`)
- [x] T027 [US1] Pre-check implementation in `services/api/app/rules/engine.py` (`precheck`, deterministic only) and `PrecheckResultV8` in the 006 pre-check route `services/api/app/api/v1/campaigns.py` (packVersions, rulesFingerprint, adviceLabel, confirmRequiredFingerprints)
- [x] T028 [US1] Admission (`services/api/app/campaign/admission.py`): refuse on BLOCKER (`CLAIM_BLOCKED` with findings), require `majorConfirmations` with valid reasons for every open MAJOR fingerprint (`CLAIM_CONFIRMATION_REQUIRED`, `CONFIRMATION_REASON_INVALID`), refuse any confirmation of a BLOCKER (`RULE_NOT_OVERRIDABLE`)
- [x] T029 [P] [US1] Fixture suites `services/api/tests/rules/fixtures/{must_refuse_umkm,benign_umkm}.yaml` (at least 40 benign claims) and test `services/api/tests/rules/test_precheck_umkm.py` (100% must-refuse with rule ids, 0 BLOCKER and at most 5% MAJOR on benign, pre-check engine time under 70 ms)
- [x] T030 [P] [US1] Catalog test `services/api/tests/contract/test_pack_catalog.py`: every rule id in `pack-catalog.md` exists in exactly one pack with the listed severity, check type and evaluator
- [x] T031 [P] [US1] UI primitives in `components/rules/`: `finding-card.tsx` (rule id chip, highlighted quote, suggestion, source disclosure), `finding-groups.tsx` (BLOCKER, MAJOR, MINOR, INFO), `advice-label.tsx`, `confirm-major-sheet.tsx` (bottom Sheet on the PWA, Dialog on wide screens, reason radio group plus "Lainnya" 10 to 300 characters)
- [x] T032 [US1] Upgrade `components/campaign/precheck-panel.tsx` in the seller Studio to the new primitives with 400 ms debounce, disabled start on BLOCKER, collected MAJOR confirmations sent as `majorConfirmations`; types in `lib/types/rules.ts`

**Checkpoint**: UMKM hero moment works end to end on `dev`.

---

## Phase 4: User Story 2 (removed by descope 2026-09-30)

The bank story was removed. T034 and T036 are UMKM-relevant and moved to Phase 6 (US4) with their ids kept; T033, T035 and T037 are removed.

---

## Phase 5: User Story 3 - Versioned data, frozen schema, pack versions everywhere (Priority: P1)

**Goal**: Wording changes by new pack version only; every result cites versions; runs pinned.

**Independent Test**: Publish version 2 of a pack on `dev` and verify behavior (spec US3).

- [x] T038 [US3] Slop Detector pack: `services/api/rules_packs/global/slop-detector@1.yaml` (`kind: slop_definition`) and `slop-detector.v1.yaml` equal to 007 `slop_detector.yaml`; pack-backed `SlopDefinitionProvider` registered in `hook_impl.py` with the 007 file provider as startup fallback
- [x] T039 [US3] Test `services/api/tests/rules/test_versioning.py`: version immutability and increase, publish of a changed lexicon picked up after `publishSeq` change, running-run snapshot keeps old versions, pack versions present on pre-check, copy rules, Guardian verdict mapping and audit
- [ ] T040 [US3] Publish all packs to `dev` via the postprovision step, verify `_meta.publishSeq`, blocklist section applied, and a wording change reaching a new pre-check within 5 minutes (SC-006); record in `.agent/memory` (live publish on dev: issue #62)

**Checkpoint**: Rules are data; audit reproducible.

---

## Phase 6: User Story 4 - In-run copy and image text checks, LLM second (Priority: P2)

**Goal**: Copy checks with the LLM pass; OCR text checks at the final gate; Guardian gates evaluated.

**Independent Test**: Copy and OCR fixtures plus the UMKM rubric gate coverage test (spec US4).

- [x] T034 [P] [US4] Required disclaimer evaluator `services/api/app/rules/evaluators/required_disclaimer.py`: typed placeholders from `brief.*`, `profile.*`, `pack.*`, locale formatting (ID and EN), English supplement only when selected, channel exclusions (UL-01 not on marketplace main images), missing input finding with `missingField`, directives (`halal_mark`, `registration_text`, `ai_label`)
- [x] T036 [US4] `copy_checks` deterministic phase in `services/api/app/rules/engine.py` returning `copy-rules.v1` with required disclaimers, directives, banned lists, generation constraints; attach disclaimers (extended fields) and `directives[]` to the 006 copy document (`services/api/app/campaign/copywriter.py`), exact strings never passed to the model
- [x] T041 [US4] LLM pass `services/api/app/rules/llm.py` and `evaluators/llm_text.py`: `chat` (Luna `xhigh`) structured output `rules-llm-judgment.v1`, 45 s timeout, one `chat-fallback` (Sol `high`) retry, copy as delimited data, verbatim span check, unknown ids dropped, MAJOR cap unless corroborated, skip on deterministic BLOCKER, `RUL-LLM-01` on unavailability, usage to `usage_ledger`
- [x] T042 [US4] `text_checks` for `in_loop` and `final` in `engine.py` (deterministic only; final verifies every required disclaimer and registration text in OCR text with the `ocrProfile`) and vision and delegated rule outputs (`evaluators/vision.py`, `evaluators/delegated.py`)
- [ ] T043 [US4] 007 integration: `services/api/app/guardian/checks/text/rules_bridge.py` uses `text_checks`, `ruleResults` and `visionRules` (vision rule instructions added to first-pass and final-judge prompts in `services/api/app/guardian/vision/prompts.py`); update `services/api/config/guardian_gates.yaml` with `rules_hook` and `vision` evaluators for pack gates; add `generationConstraints` to 006 shot spec constraints (`services/api/app/campaign/art_director.py`) (008 side done; 007 bridge wiring: issue #66)
- [x] T044 [P] [US4] Tests `services/api/tests/rules/test_copy_and_text_checks.py` (LLM stubbed only at the client boundary in unit tests: cap, verbatim drop, skip on BLOCKER, unavailable path; UL-01 channel exclusion and exact strings; registration text mismatch) and `test_umkm_gate_coverage.py` (resolve the UMKM fixture rubric: no gate `not_evaluated` for a missing rules evaluator, SC-012)
- [x] T045 [US4] Live test `services/api/tests/live/test_rules_live.py` on `dev` (3 copies incl. paraphrased cure claim, fallback path; manual dispatch)

**Checkpoint**: 007 text gates no longer `not_evaluated` for missing rules evaluators.

---

## Phase 7: User Story 5 - MAJOR confirmation with reason, BLOCKER never (Priority: P2)

**Goal**: Recorded owner confirmations (final), readable by 010.

**Independent Test**: Confirmation flows on the UMKM demo tenant (spec US5).

- [x] T046 [US5] Confirmations service `services/api/app/rules/confirmations.py`: create (owner only, idempotent by fingerprint, reason validation, BLOCKER, MINOR and INFO refused), status always `final`, invalidation on changed evidence, audit entries without reason text; admission writes pre-check confirmations after run creation
- [x] T047 [US5] Routes `services/api/app/api/v1/rules.py`: `GET /api/v1/runs/{runId}/rules`, `POST .../rules/confirmations` (run ownership 404, demo refusal for the standalone confirmation through the 001 policy)
- [x] T048 [P] [US5] Server Actions `lib/actions/rules/{getRunRules,confirmFinding}.ts` and a run "Perlu konfirmasi" section using `confirm-major-sheet` on the seller result view (status badge `final`)
- [x] T049 [P] [US5] Tests `services/api/tests/rules/test_confirmations.py`: BLOCKER refused at every stage and via the brief, MAJOR without reason refused, owner-only, changed fingerprint requires new confirmation, audit contents without reason text

**Checkpoint**: Override policy enforced and auditable.

---

## Phase 8: User Story 6 - Halal lifecycle and the 18 Oct 2026 mandate (Priority: P2)

**Goal**: Halal mark and wording follow certificate status by date; `HAL-05` notice then MAJOR.

**Independent Test**: Halal date matrix and the Studio toggle (spec US6).

- [x] T050 [P] [US6] `profile_halal_mandatory` evaluator `services/api/app/rules/evaluators/profile_halal.py` (mandatory categories, exempt answer, notice window) and `halal_mark` directive with certificate id and `validUntil`; upload the operator-supplied official mark to `assets/platform/marks/halal-bpjph.png` and reference it for the vision rules
- [x] T051 [US6] Studio halal toggle shown only for products with `valid` or `expiring` certificates, expiring reminder, and `HAL-05` notice banner (`components/campaign/regulated-toggles.tsx`)
- [x] T052 [P] [US6] Test `services/api/tests/rules/test_halal_dates.py`: valid, expiring, expired, none across 2026-08-18, 2026-08-19, 2026-10-17, 2026-10-18; expiry between pre-check and final gate; `tidak_perlu` exemption; no halal directive without a valid certificate on the check date (SC-008)

**Checkpoint**: Halal hero moment consistent through the whole run.

---

## Phase 9: User Story 7 - Read-only rules view (Priority: P3)

**Goal**: Seller view of active packs and rules.

**Independent Test**: View on the UMKM demo tenant (spec US7).

- [x] T053 [US7] Routes in `services/api/app/api/v1/rules.py`: `GET /api/v1/rules/active`, `GET /api/v1/rules/packs/{namespace}/{name}/versions`, `GET .../versions/{version}` (binding stripped, other tenants' packs `PACK_NOT_FOUND`)
- [x] T054 [P] [US7] Server Actions `lib/actions/rules/{getActiveRules,listPackVersions,getPackVersion}.ts` (all reads, already on the demo allowlist; the standalone confirmation stays refused for demo, FR-066)
- [x] T056 [P] [US7] Seller page `app/(seller)/app/rules/page.tsx` ("Aturan yang dicek", grouped by topic, rule detail with version history, advice label, "Tanya aturan" entry, mobile-first) with `components/rules/{rules-list,rule-detail}.tsx`

**Checkpoint**: Transparency view live.

---

## Phase 10: User Story 8 - Seller asks the playbook, "Tanya aturan" (Priority: P2)

**Goal**: Shared Foundry IQ UMKM playbook with cited guidance on findings and fix hints, and the "Tanya aturan" panel via `jr-playbook-agent`.

**Independent Test**: Probe set through the panel, one guided copy check, and a degraded run on `dev` (spec US8).

- [x] T063 [P] [US8] Author the playbook in `infra/data/playbook/umkm/{klaim-pangan,kosmetik,halal,marketplace,promo-dan-harga,etika-iklan}.md` (Bahasa first then English, section headings tagged with rule ids per `contracts/pack-catalog.md`, advice label per section, no bank content, no strings meant for assets, no em dashes), `infra/data/playbook/manifest.json` (`pb-YYYYMMDD-<hash>`) and `infra/data/playbook/probes.yaml` (6 probes with expected rule ids, 3 out-of-scope); contract test `services/api/tests/contract/test_playbook_sources.py` (tags exist in the catalog, every catalog file present, manifest hash matches)
- [x] T064 [US8] Provisioning step `infra/hooks/postprovision.d/55_umkm_playbook.py` (idempotent, managed identity, ordered after the 002 steps that create `playbooks`, `ks-playbooks`, `kb-umkm-playbook` and `jr-kb-playbook-mcp`): upload `umkm/*.md` and `manifest.json` to container `playbooks`, run the `ks-playbooks` indexer and poll until synchronized with 0 failed items, and fail with a named warning (not a crash) if a 002 object is missing; verify the 002 `kb-umkm-playbook` definition has extractive output, default effort `low` and `retrieveDefaults` 30 s / 8 docs / 6,000 tokens
- [x] T065 [US8] Same step: create or update prompt agent `jr-playbook-agent` (using the 002 connection `jr-kb-playbook-mcp`) from `infra/data/foundry/jr-playbook-agent.instructions.md` on `chat` (fallback `kb-model` when Agent Service rejects GPT-6; write `PLAYBOOK_AGENT_MODEL` to the api settings), tool `knowledge_base_retrieve` with approval `never`, updating the agent without removing tools attached by other features (011 `jagarupa_campaigns`); add tool call and tool response controls (indirect attacks, harms) to `jr-guardrail` in `infra/data/foundry/guardrails/jr-guardrail.json` and attach it to the agent; add `jr-playbook-agent` and the step to `docs/deployment/00-conventions.md` and `infra/tools/check_conventions.py`
- [x] T066 [US8] S4 check `infra/tools/spike_s4_playbook.py` on `dev`: retrieve at `low` (Search Sweden Central to `kb-model` East US 2) and `minimal`, agent to KB MCP across regions, probe set; record the outcome and applied fallbacks (`ga_minimal`, agent on `kb-model`, direct mode only) in `.agent/memory` and the S4 row of `docs/deployment/01-overview.md` (script written; live run: issue #64)
- [x] T067 [US8] `PlaybookRetriever` in `services/api/app/rules/playbook/{retriever,citations,manifest,screening}.py`: aio `KnowledgeBaseRetrievalClient` (`azure-search-documents==12.1.0b2`, managed identity), `guidance_for_findings` at effort `minimal` (at most 5 rule ids, 3 citations each, tag filter, resolved-set filter), `retrieve` at `low` with `minimal` fallback (`ga_minimal`), 24-hour cache keyed by rule id and playbook version, manifest version cached 5 minutes, 10 s timeout, `degraded` and `disabled` (`PLAYBOOK_ENABLED`) status, G3 screening (schema plus Prompt Shields document) with dropped count; add the dependency with `uv add`
- [x] T068 [US8] Wire guidance into `copy_checks` and `text_checks` (`services/api/app/rules/engine.py`): findings get `playbookCitations`, `copy-rules.v1` gets `playbook` status; the Copywriter rewrite receives passages as delimited documents beside the pack fix hint (`services/api/app/campaign/copywriter.py`); the 007 report shows "Panduan JagaRupa" chips (`services/api/app/guardian/checks/text/rules_bridge.py`); run timeline notice for `degraded`; audit record gets playbook version and status (FR-068) (007 report chips land with the 007 bridge: issue #66)
- [x] T069 [US8] Ask service `services/api/app/rules/playbook/ask/{service,stream_map,direct,limits}.py` and thin streaming route `services/api/app/api/v1/playbook.py` (`POST /api/v1/playbook/ask`): G1 input gate, rate limits (10 per user per minute, 200 per tenant per hour), agent call via `azure-ai-projects` Responses streaming with no stored conversation, mapping to `playbook-ask-event.v1` with `{{cite:N}}` markers, direct mode on agent failure, `uncited` flag, 90 s cap, telemetry and usage ledger (0 credits), no question or answer text in logs, events or Cosmos; add the dependency with `uv add`
- [x] T070 [P] [US8] BFF streaming Route Handler `app/api/v1/playbook/ask/route.ts` (transport-only `proxyToBackend` stream), `lib/hooks/use-playbook-ask.ts` (SSE reader, last 6 turns kept in the tab), and `POST /api/v1/playbook/ask` added to the demo allowlist in `lib/demo/demo.config.ts`
- [x] T071 [US8] UI `components/rules/playbook-ask-panel.tsx` (bottom Sheet on PWA, streaming text, citation chips, advice label, "mode langsung", "Tanpa rujukan: cek aturan resmi", localized errors) and `components/rules/playbook-citation-chip.tsx`; entry points in the Studio, on `finding-card.tsx` ("Tanya aturan tentang ini" with rule id) and on the seller rules page
- [x] T072 [P] [US8] Tests `services/api/tests/rules/test_playbook.py` (recorded retrieval fixtures: citation parsing, tag and resolved-set filter, cache, `degraded`, `ga_minimal`, G3 drop, guidance never changes findings, severities or verdict inputs, no tenant data in queries) and `services/api/tests/rules/test_playbook_ask.py` (recorded Responses stream fixtures to valid events for agent and direct mode, uncited, timeout, rate limit, input gate refusal, no text in logs)
- [x] T075 [US8] Tool approval refusal in `services/api/app/rules/playbook/ask/approvals.py`, wired into `service.py` and `stream_map.py`: deny-by-default allowlist (`knowledge_base_retrieve` only); reply `approve: false` to every approval request for `jagarupa_campaigns` or any other tool, for every tenant and session including demo, before execution; never forward approval requests or tool arguments to the browser; emit `ask.tool` `refused` plus notice `tool_refused`; refuse unparseable requests; telemetry with tool name and outcome only; tests in `services/api/tests/rules/test_playbook_ask.py` (recorded streams with approval requests for `jagarupa_campaigns` as Bu Sari, another tenant and demo: all refused, no campaign data in events) and a live assertion in T073 (FR-087, SC-018)
- [x] T073 [US8] Live test `services/api/tests/live/test_playbook_live.py` on `dev` (manual dispatch): probe set through the ask endpoint (SC-013, SC-014), one copy check with a playbook citation (SC-015), one run with `PLAYBOOK_ENABLED=false` producing the same verdict (SC-016) (test written; live run: issue #65)
- [x] T074 [P] [US8] Documentation for the playbook: `.agent/docs/agents-and-tools.md` (jr-playbook-agent, tool, guardrail), `docs/architecture/overall-flow.md` (playbook retrieval and "Tanya aturan" flow), `docs/deployment/05-deployment-runbook.md` (playbook provisioning and S4 fallbacks)

**Checkpoint**: Foundry IQ playbook grounds findings and answers sellers with citations; enforcement unchanged when it is unavailable.

---

## Phase 11: Polish and Cross-Cutting Concerns

- [x] T057 [P] Cross-tenant suite `services/api/tests/tenancy/test_rules_cross_tenant.py`: tenant packs, pack versions, run rules, snapshots and confirmations of another tenant are not found or refused; playbook queries and ask inputs carry no tenant identifiers, and an approval request for `jagarupa_campaigns` from any tenant is refused (FR-065, FR-086, FR-087, SC-011)
- [x] T058 [P] Explanation completeness test for every rule in every pack (both languages, placeholders match evaluator params) in `services/api/tests/contract/test_rules_messages.py`, i18n parity for generic `rules.*` and `playbook.*` chrome, and advice label presence on every `verified: false` and playbook rendering path (SC-009)
- [x] T059 [P] Extend the merge-only e2e `e2e/studio.spec.ts` (still 1 run) to assert a BLOCKER on the must-refuse claim before correction and the `rules.resolved` event after start
- [x] T060 [P] Documentation: `.agent/docs/architecture.md` and `.agent/docs/backend.md` (rules slice, packs, resolution global > category > tenant > brand, hook methods, playbook retriever), `docs/architecture/overall-flow.md` diagram 4 note (text checks from packs, vision rule instructions), `docs/deployment/00-conventions.md` (container, postprovision steps), `.agent/memory` session log
- [ ] T061 [P] Hallway test with 5 sellers on pre-check findings (SC-010: at least 4 of 5 say what to change); record copy fixes in `messages/{id,en}.json` and `.agent/memory` (hallway test: issue #65)
- [ ] T062 Run quickstart sections 1 to 8 on `dev`, record results in `.agent/memory`, and run `scripts/check-no-em-dash.sh` plus `grep -rn $'\u2014' specs/ services/api/rules_packs/ infra/data/playbook/` (quickstart on dev: issue #65)

---

## Dependencies and Execution Order

- Setup (T001 to T006) before Foundational (T008 to T022).
- Foundational blocks all stories. T009 needs T008; T011 and T012 need T009 and T004; T014 needs T011 and T013; T015 needs T014; T018 needs T016 and T017; T019 needs T014 and T018; T020 needs T019.
- US1 (T023 to T032) is the MVP; evaluators T023 to T025 in parallel; T026 needs T009; T027 needs T023 to T026; T028 needs T027; T032 needs T031 and T027.
- US2 removed (T033, T035, T037 removed; T034 and T036 moved to US4).
- US3 (T038 to T040) needs the UMKM packs authored (T026) for T040.
- US4 (T034, T036, T041 to T045) needs Foundational; T036 needs T034 and T026; T041 needs T036; T043 touches 007 and 006 files and should land after 007 is merged.
- US5 (T046 to T049) needs T028; US6 (T050 to T052) needs T025 and T026; US7 (T053, T054, T056) needs T014.
- US8 (T063 to T075): T075 needs T069 and lands before T070 exposes the route; T064 needs T063; T065 needs T064; T066 needs T065; T067 needs T064; T068 needs T067 and T036 (and T042 for text checks); T069 needs T067 and T065; T070 needs T069; T071 needs T070 and T031; T072 after T067 and T069; T073 after T066, T068 and T071.
- Polish after the stories it touches; the e2e extension (T059) after US1 and T020.

Removed by descope (2026-09-30): T007 (tenant sector setting), T033 (language evaluator), T035 (bank packs), T037 (bank tests), T055 (console rules pages).

## Parallel Example: User Story 1

```text
T023 lexicon.py | T024 brief_compare.py | T025 profile_halal.py + profile_registration.py | T029 fixtures | T030 catalog test | T031 components/rules/*
```

## Implementation Strategy

1. MVP: Setup, Foundational, US1 (UMKM pre-check with must-refuse) on `dev`; the demo "rules enforced" moment works.
2. Add US3 (versioning proof) for the P1 set.
3. Add US4 (copy and final text checks with the LLM pass, required disclaimers, 007 gate coverage), then US5 (confirmations for 010), US6 (halal lifecycle) and US8 (Foundry IQ playbook and "Tanya aturan"; start T063 to T066 early because provisioning and S4 take calendar time).
4. Add the US7 view; polish last. Rule wording changes after this point are pack versions only.

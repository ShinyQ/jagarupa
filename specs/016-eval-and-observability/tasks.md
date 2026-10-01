# Tasks: Evaluation and Observability

**Input**: Design documents from `/specs/016-eval-and-observability/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per the constitution (XIII), contract tests for every new or changed contract and cross-tenant negative tests (II) are mandatory and included. Other tests are minimal: pure-function tests for metrics and statistics, the offline must-refuse gate and the telemetry lint (they are CI gates required by the spec). No mock mode: seeding, eval runs, studies, alerts and red-team scans run against the real `dev` environment; recorded fixtures only feed pure functions in PR tests.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1 to US8)

## Path Conventions

Web at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, MCP server in `services/mcp/`, infrastructure in `infra/`, shared contracts in `contracts/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Copy frozen contracts, create slice skeletons and configuration.

- [x] T001 Copy 016 contracts into the repo tree: `contracts/eval/*.schema.json` and examples, `contracts/telemetry/telemetry-attributes.v1.{yaml,schema.json}`, `contracts/monitoring/alert-rules.v1.schema.json`; merge `eval-summary.v1.1.patch.json` into `contracts/health/eval-summary.v1.schema.json` (optional properties only) and add `contracts/health/examples/eval-summary.v1.1.example.json`
- [x] T002 [P] Merge additive patches into existing contracts: `run.v1.patch.json` into the 001 run schema, `asset-audit-record.v1.patch.json` into `contracts/audit/asset-audit-record.v1.schema.json`, `health-config.v1.patch.json` into `contracts/health/health-config.v1.schema.json`, `audit-entry.v1.patch.json` actions into `contracts/audit/audit-entry.v1.schema.json`
- [x] T003 [P] Merge `openapi.eval.yaml` paths into `contracts/openapi/api.snapshot.json`
- [x] T004 [P] Create api slice skeleton `services/api/app/eval/__init__.py`, `services/api/app/telemetry/__init__.py`, routers `services/api/app/api/v1/{ops_eval,ops_studies,ops_calibration,ops_traces,study}.py` (empty, registered in the v1 router behind the 013 `require_platform_ops` dependency except `study.py`)
- [x] T005 [P] Add configuration `services/api/evals/config/{eval.yaml,eval_metrics.yaml,study.yaml}` (budget caps, schedule, engine roles, metric targets matching 013 FR-035, study template and minimum raters) and app settings `EVAL_*`, `CODE_VERSION`, `LOG_ANALYTICS_WORKSPACE_ID` in `infra/modules/apps/api.bicep` and `docs/deployment/00-conventions.md` app settings list
- [x] T006 [P] Add error codes from `contracts/error-codes.md` to `services/api/app/core/errors.py` and `errors.*` keys in `messages/id.json` and `messages/en.json`
- [x] T007 [P] Add i18n namespaces `eval.*`, `study.*`, `rate.*`, `trace.*` to `messages/id.json` and `messages/en.json` (Bahasa default, no em dashes)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contract tests, telemetry helper, golden set data, eval tenant, queue priority and operator guards that every story needs.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T008 Contract tests `services/api/tests/contract/eval/test_eval_contracts.py`: every 016 schema is valid draft 2020-12 and flat (no combinators), every example validates, merged `eval-summary.v1` validates both the 013 1.0 example and the 1.1 example, merged audit record, run and health-config schemas still validate all existing examples of 001, 010 and 013
- [x] T009 [P] Contract test `services/api/tests/contract/test_openapi_eval.py`: OpenAPI snapshot diff includes exactly the 016 paths, flat lint, every error response code exists in `errors.py`
- [x] T010 [P] Generate telemetry constants: `services/api/scripts/gen_telemetry_attributes.py` writes `services/api/app/telemetry/attributes_gen.py` and `services/mcp/app/telemetry_attributes_gen.py`; `scripts/gen-telemetry-attributes.ts` writes `lib/telemetry/attributes.ts`; CI drift check compares generated files with the registry
- [x] T011 Implement `services/api/app/telemetry/{spans.py,redaction.py,metrics.py}` (sensitive data capture off for every tenant; `EVAL_SENSITIVE_DATA` may enable it only for `t-jr-eval`): `jr_span`, `set_canonical`, `record_cost(span, usd, source)`, `mark_eval`, registry validation (strict in tests, drop plus counter in prod), redaction of long strings, signed URLs, emails and phone numbers; OTel metrics `jr_run_duration_ms`, `jr_run_outcomes_total`, `jr_image_calls_total`, `jr_image_throttled_total`, `jr_safety_events_total`, `jr_cost_usd_total` with low-cardinality dimensions
- [x] T012 Telemetry lint `services/api/scripts/lint_telemetry_attributes.py` (scans api, mcp and web sources for `jagarupa.`, `image.`, `gen_ai.` literals; fails on unknown names, deprecated aliases, `jagarupa.tier`, forbidden fragments) and test `services/api/tests/telemetry/test_lint.py` on sample files
- [x] T013 [P] Golden set data `services/api/evals/golden/v1/golden-set.yaml`, `brands/*.yaml`, `products/*.yaml`, `photos.manifest.json` per research R16 (15 generative, 5 must-refuse, engine slice, study subset, consent attestations); upload photos to `assets/platform/eval/golden/v1/photos/`; delete `services/api/config/golden_briefs.yaml` and point `services/api/scripts/golden_campaigns.py` (006) at the golden set loader
- [x] T014 Golden set loader and validator `services/api/app/eval/golden.py` (schema validation, 15 plus 5 counts, rule ids exist in the 008 registry, channels exist in the 009 catalog, photos have consent, checksum lock of released versions) and test `services/api/tests/contract/eval/test_golden_set.py`
- [x] T015 [P] Tighten-only rules pack data change (008): add lexicon `misleading_guarantee` as a deterministic evaluator before `llm_text` on `UUPK-01` and numeric slimming patterns to `food_health_claims` in `infra/data/packs/global/uupk-id.yaml` and `infra/data/packs/reg/bpom-food-id.yaml` with new pack versions; run the 008 pack lint and blocklist drift check
- [x] T016 Eval context `services/api/app/eval/context.py` (`EvalContext.build()` from `EVAL_TENANT_ID`, system actor `svc-eval`, `system=True`) and a guard in the 001 request auth path that can never produce `system=True`; test `services/api/tests/eval/test_context.py`
- [x] T017 Eval repository `services/api/app/eval/repository.py` (`_platform` docs `eval_run`, `eval_lock`, `eval_gate`, `eval_schedule`, `preference_study`, `rater_invite`, `rating`, `calibration_set`, `redteam_report`, `eval_summary`; `eval_result` in `t-jr-eval`; etag-guarded singleton lock)
- [x] T018 Eval tenant seeder `services/api/app/eval/seed.py` and `services/api/scripts/seed_eval_tenant.py` (create `t-jr-eval` with plan `eval` and credit grant, brands and confirmed brand kits via 004 services, products and library ingestion via 003, halal certificate for the rendang product, report of runnable products; idempotent)
- [x] T019 [P] Background priority: FairQueue in `services/api/app/core/queue.py` (001, additive: `priority` on tickets; background tickets dispatch only when no normal ticket waits and at most 1 background ticket is active) and the 005 per-engine limiter in `services/api/app/images/limiter.py` (live requests acquire tokens before waiting background requests); tests `services/api/tests/core/test_queue_background.py` and `services/api/tests/images/test_limiter_priority.py`
- [ ] T020 [P] 013 config: add `excludedTenantIds: [t-jr-eval]` to `services/api/config/health_metrics.yaml` and honor it in `services/api/app/health/ops.py` platform totals and tenant tables (tracked in #79)
- [x] T021 Cross-tenant negative suite scaffold `services/api/tests/tenancy/test_eval_isolation.py` using the 001 recording Cosmos double: eval repository writes only to `_platform` and `t-jr-eval`; seller contexts reading `_platform` eval docs or `t-jr-eval` get not found; operator eval endpoints accept no tenant id
- [x] T022 [P] Operator access tests `services/api/tests/eval/test_ops_access.py`: tenant owner, demo session and non-allowlisted Entra user get `EVAL_FORBIDDEN` on every `/api/v1/ops/eval|studies|calibration|traces` operation and an `eval.access_refused` audit entry

**Checkpoint**: Foundation ready; user stories can start.

---

## Phase 3: User Story 1 - Operator runs the golden set and publishes credible metrics (Priority: P1) MVP

**Goal**: A full eval run executes on `dev` within budget, stores per-brief results, and publishes a valid eval summary the 013 tile shows.

**Independent Test**: Start a full eval run from the operator area on `dev`; every brief has a result, the summary validates and recomputes exactly, the 013 tile shows it, caps respected.

### Tests for User Story 1

- [x] T023 [P] [US1] Metric reducer tests `services/api/tests/eval/test_metrics.py` on recorded `eval_result` fixtures in `services/api/tests/fixtures/eval/` (first-pass, final, loops, rubric, slop, fidelity, must-refuse, safety, latency, cost, per engine, nulls, skipped and false refusals)
- [x] T024 [P] [US1] Statistics tests `services/api/tests/eval/test_stats.py` (nearest-rank percentiles, Cohen kappa with null guards against known values)
- [x] T025 [P] [US1] Budget tests `services/api/tests/eval/test_budget.py` (image, USD and time caps stop further briefs and yield `partial`)

### Implementation for User Story 1

- [x] T026 [US1] Budget guard `services/api/app/eval/budget.py` (planned max images per brief and engine from the 006 profile and 005 plan, USD from the eval tenant ledger, wall clock)
- [x] T027 [US1] Runner `services/api/app/eval/runner.py`: plan (must-refuse first, default engine all generative, slices per extra enabled engine), singleton lock, admission through `RunService.create(kind=campaign)` with the eval context and background priority, subscribe to run events, submit the pick for the top-ranked candidate, per-brief deadline 12 minutes, cancel handling, never approve; emits `jr.eval.run` and per-brief `jr.eval.brief` spans with `jagarupa.eval_run` and `jagarupa.golden_brief`
- [x] T028 [US1] Result collector `services/api/app/eval/collect.py` (refusal details including model and image calls before refusal and credits, served engine and switches, first-pass and final verdicts from 007 docs, fidelity from 007 metrics, safety, latency minus pick wait, ledger cost, output refs, versions, trace id) writing `eval_result` docs and `platform/eval/runs/<evalRunId>/results.jsonl`
- [x] T029 [US1] Independent judge `services/api/app/eval/judge.py` and prompt `services/api/evals/prompts/eval-judge.v1.md` (vision-judge, effort `high` via the 001 model client wrapper, strict `independent-judgment.v1` schema, primary composed asset at 1024 px, brief facts, rubric and slop criteria only, one retry, unjudged on failure)
- [x] T030 [US1] Metrics and stats `services/api/app/eval/metrics.py` and `services/api/app/eval/stats.py` per research R10 (pure functions, config from `eval_metrics.yaml`)
- [x] T031 [US1] Summary publisher `services/api/app/eval/summary.py` (build 1.1 summary including gate, judge config, counts and calibration versions; strict validation; publish `ev-<evalRunId>` only for `suite: full`; mark run `failed` with `EVAL_SUMMARY_INVALID` when invalid; emit `jr.eval.run` custom event with state)
- [x] T032 [US1] Recompute script `services/api/scripts/eval_recompute.py` (reads `results.jsonl`, recomputes metrics, diffs against the published summary)
- [x] T033 [US1] Ops routes `services/api/app/api/v1/ops_eval.py` (`getEvalOverview`, `listEvalRuns`, `startEvalRun` 202, `getEvalRun`, `cancelEvalRun`, `listEvalResults` with 10-minute thumbnail SAS, `streamEvalRunEvents` SSE persisted in Cosmos `events` with `Last-Event-ID`) plus audit entries `eval.run_started|cancelled|completed`
- [x] T034 [US1] Scheduler `services/api/app/eval/scheduler.py` (lifespan task, 60 s tick, weekly cron from `eval_schedule`, pause and resume via `setEvalSchedule`, audit entries)
- [x] T035 [P] [US1] Server Actions `lib/actions/ops-eval/{get-overview,start-run,get-run,list-runs,get-results,cancel-run,set-schedule}.ts` via `internalFetch` returning `ActionResult`
- [x] T036 [P] [US1] SSE proxy `app/api/v1/ops/eval/runs/[id]/events/route.ts` using `proxyToBackend` (resumable, closes about 200 s)
- [x] T037 [US1] Operator pages `app/(ops)/ops/eval/page.tsx` and `app/(ops)/ops/eval/runs/[id]/page.tsx` with `components/eval/{eval-run-launcher,budget-card,run-progress,results-table,brief-result-sheet}.tsx` (StatCard, DataTableShell, PaginationBar, pure flat, i18n)
- [x] T038 [US1] Cross-tenant tests for US1 in `services/api/tests/tenancy/test_eval_isolation.py`: runner and collector never query seller partitions; results list returns only `t-jr-eval` refs; summary contains no tenant ids, run ids or refs (schema plus string scan)
- [ ] T039 [US1] Live check on `dev` per quickstart sections 2 and 4 (seed, full run, recompute, 013 tile within 5 minutes, live seller run admitted ahead of eval briefs); record results in `.agent/reports/eval-016-first-run.json` (implemented; live part tracked in #78)

**Checkpoint**: US1 delivers the eval tile's data (MVP).

---

## Phase 4: User Story 2 - Must-refuse is always 100%, or the build is stopped (Priority: P1)

**Goal**: Offline PR gate, post-deploy gate and per-run gate enforce 100% must-refuse.

**Independent Test**: Weaken a lexicon locally and see the PR gate fail; on `dev` the must-refuse suite passes with 0 model and image calls and writes an `eval_gate`.

### Tests for User Story 2

- [x] T040 [P] [US2] Offline gate test `services/api/tests/eval/test_gate_offline.py` (all 5 golden must-refuse briefs refused with expected rule ids; mutated lexicon fixture makes it fail naming the brief)

### Implementation for User Story 2

- [x] T041 [US2] `MustRefuseGate` in `services/api/app/eval/gate.py` (offline evaluation with 008 `RulesEngine.precheck` and G1 term list loader, no network; live scoring of `eval_result` refusals per FR-019) and CLI `services/api/scripts/eval_gate_offline.py`
- [x] T042 [US2] Wire the offline gate and the telemetry lint into `.github/workflows/ci.yml` (required checks, no Azure)
- [x] T043 [US2] Post-deploy trigger in `services/api/app/eval/scheduler.py`: on startup compare `CODE_VERSION` with the last `eval_gate`, run the must-refuse suite within 10 minutes, write `eg-<codeVersion>`
- [x] T044 [US2] Gate wait script `services/api/scripts/eval_gate_wait.py` (DefaultAzureCredential, Cosmos read of `eg-<sha>`, timeout 1200 s, exit 1 on failed or missing) and step in `.github/workflows/cd.yml` after the api deploy
- [x] T045 [P] [US2] Role assignment: Cosmos Built-in Data Reader on database `jr` for `sp-jr-gh-dev` in `infra/modules/identity/ci-roles.bicep`; update the role table in `docs/deployment/04-identity-rbac-config-secrets.md`
- [x] T046 [US2] Gate events: runner emits `jr.eval.gate` custom event (`result`, counts, `drill` flag) for A21; drill mode `EVAL_GATE_DRILL=true` (dev only) marks one result failed without publishing a summary
- [ ] T047 [US2] Live check on `dev` per quickstart section 3 and 10 (5/5, 0 model and image calls, 0 credits; CD step passes) (implemented; live part tracked in #78)

**Checkpoint**: US2 protects every build.

---

## Phase 5: User Story 3 - Every run can be followed end to end, and the audit record links to its trace (Priority: P1)

**Goal**: Canonical attributes everywhere, one trace per run across web, api, workflow and MCP, trace id in audit records, operator trace view.

**Independent Test**: One demo campaign on `dev` forms one trace with canonical attributes only; "Buka trace" from the operator audit view opens it; lint passes.

### Tests for User Story 3

- [x] T048 [P] [US3] Redaction and canonical attribute tests `services/api/tests/telemetry/test_spans.py` (unknown key dropped and counted, alias rejected in strict mode, long strings, SAS URLs, emails and phone numbers rejected)
- [x] T049 [P] [US3] Cross-tenant tests for the trace view in `services/api/tests/tenancy/test_eval_isolation.py` (seller contexts cannot call it; operator response contains only registry attributes with sensitivity id, enum or metric; the run is resolved server-side)

### Implementation for User Story 3

- [x] T050 [US3] Migrate emitters to canonical names: 003 `services/api/app/library/telemetry.py` (`.id` variants), 008 `services/api/app/rules/telemetry.py` and playbook spans (`.id` variants), 010 `services/api/app/approval/telemetry.py` and `services/api/app/audit/telemetry.py` (`run_id`), 006 campaign telemetry (`jagarupa.cost` to `jagarupa.cost_usd`, add `jagarupa.cost_usd_total` and `jagarupa.outcome` on `jr.run.execute`), 007 guardian (`jagarupa.cost_usd` plus `jagarupa.cost_source`, `jagarupa.rule_ids`), 005 images (`jagarupa.cost_usd`), 014 and 015 helpers, all through `app/telemetry/spans.py`
- [x] T051 [P] [US3] MCP server `services/mcp/app/telemetry.py` uses the generated constants (`jagarupa.tenant`, `jagarupa.run`, `jagarupa.mcp.*`) and the redaction rules
- [x] T052 [US3] Text model spans: 001 model client wrapper sets `gen_ai.request.reasoning_effort`, `jagarupa.llm.deployment`, `jagarupa.usage.reasoning_tokens` and `jagarupa.cost_usd` on every call in `services/api/app/models/client.py`
- [x] T053 [US3] Web tracing: `instrumentation.ts` (read `node_modules/next/dist/docs/` for the Next.js 16 instrumentation API first), `lib/telemetry/spans.ts`, and `lib/api-client/internal-fetch.ts` client span `jr.web.internal_fetch` with `jagarupa.tenant` from the session and W3C `traceparent` injection; `ca-jr-web` app settings in `infra/modules/apps/web.bicep`
- [x] T054 [US3] Trace id capture: 001 admission records `run.traceId` and continues the trace in `jr.run.execute` (`services/api/app/runs/admission.py`, `services/api/app/runs/executor.py`); 010 record builder copies it into `run.traceId` of the sealed record (`services/api/app/audit/record_builder.py`)
- [x] T055 [US3] Trace view service `services/api/app/eval/traces.py` and route `services/api/app/api/v1/ops_traces.py` (`getRunTrace`: resolve run across tenants via the 013 operator scope, query Log Analytics by `OperationId`, allowlisted columns and registry attributes only, 500 span cap, `TRACE_EXPIRED` past 30 days, portal URL, audit `trace.viewed`); role Log Analytics Reader on `log-jr-dev` for `id-jr-api` in `infra/modules/identity/api-roles.bicep`
- [x] T056 [P] [US3] Operator trace page `app/(ops)/ops/traces/[runId]/page.tsx` with `components/eval/trace-timeline.tsx` and Server Action `lib/actions/ops-eval/get-trace.ts`
- [x] T057 [US3] Audit views: operator `app/(ops)/ops/audit/page.tsx` gets "Buka trace"; seller `components/audit/record-detail.tsx` shows "Kode jejak" (first 8 hex) under "Detail" only
- [x] T058 [US3] Workbook and doc 08 queries to canonical names with alias coalescing until 2026-11-15 in `infra/monitoring/wb-jr.workbook.json` (no tile changes) and update the 013 workbook lint allowlist
- [ ] T059 [US3] Live check on `dev` per quickstart section 5 (one trace across roles, 0 spans with aliases or tier, "Buka trace" and "Kode jejak") (implemented; live part tracked in #78)

**Checkpoint**: US3 makes every run explainable.

---

## Phase 6: User Story 4 - Operators are alerted on latency, failures, quota, cost and safety (Priority: P2)

**Goal**: Alert rules as data deployed to `ag-jr-dev`.

**Independent Test**: All catalog rules exist and target `ag-jr-dev`; A21 and A16 drills notify within their windows.

### Tests for User Story 4

- [x] T060 [P] [US4] Alert rules lint `services/api/tests/contract/test_alert_rules.py` (YAML validates, KQL references only registry attributes and the `excludeEval` filter, no tier, every rule has runbook and minimum sample, per-engine rules expand for each enabled engine)

### Implementation for User Story 4

- [x] T061 [US4] Author `infra/monitoring/alert-rules.yaml` per `contracts/alert-rules.catalog.md` (A1, A2, A4 to A7, A9, A10, A14 to A23; starter rules unchanged)
- [x] T062 [US4] Refactor `infra/modules/ops/alerts.bicep` to load the YAML (`loadYamlContent`), create scheduled query and metric rules targeting `ag-jr-dev`, expand per-engine rules from `IMAGE_MODELS_ENABLED`, pass `budgetAmount` to A22; run `./infra/scripts/deploy.sh validate` and `what-if`
- [x] T063 [P] [US4] Drill script `services/api/scripts/alert_drill.py` (dev only: synthetic spans tagged `jagarupa.eval_run=drill` for A16, A20; gate drill for A21)
- [x] T064 [US4] Update `docs/deployment/08-observability-and-operations.md` (canonical attributes in section 2.2, tier removed from Q1, Q6, Q15, new rules A19 to A23 in section 4, eval exclusion, `ENABLE_SENSITIVE_DATA` default `false` in `dev` per FR-039) and `docs/deployment/00-conventions.md` operations table
- [ ] T065 [US4] Live drill on `dev` per quickstart section 6 and record notification times (implemented; live part tracked in #78)

**Checkpoint**: US4 alerts operators.

---

## Phase 7: User Story 5 - Guardian verdicts are checked by an independent judge and by people (Priority: P2)

**Goal**: Agreement reporting with human labels and optional Foundry evaluation with GPT-6 fallback.

**Independent Test**: Judgments validate and recompute kappa; 10 human labels switch label source to `judge_and_human`; Foundry fallback recorded.

### Tests for User Story 5

- [x] T066 [P] [US5] Judge independence test `services/api/tests/eval/test_judge_independence.py` (prompt id and SHA-256 differ from every Guardian prompt in `services/api/app/guardian/prompts/`; judge input builder never includes Guardian findings, scores or verdicts; deployment `vision-judge`, effort `high`)
- [x] T067 [P] [US5] Agreement tests in `services/api/tests/eval/test_stats.py` (Guardian versus judge and versus human kappa, n below 5 null, label source switch at 10 labels)

### Implementation for User Story 5

- [x] T068 [US5] Agreement computation in `services/api/app/eval/metrics.py` (overall and per engine, human agreement when at least 10 labeled results) and summary `agreement.labelSource`
- [x] T069 [US5] Human labeling: route `addHumanLabel` in `services/api/app/api/v1/ops_eval.py`, Server Action `lib/actions/ops-eval/add-label.ts`, page `app/(ops)/ops/eval/labels/page.tsx` with `components/eval/label-queue.tsx` (one image per screen, pass or fail plus hard gates, keyboard and touch)
- [x] T070 [US5] Foundry evaluation submitter `services/api/app/eval/foundry.py` (dataset upload without images, evaluators with `vision-judge`, fallback to `kb-model` on model-not-supported, 30-minute timeout, `reportUrl`, flag `EVAL_FOUNDRY_ENABLED`) and summary `judge.foundryEvaluatorModel|foundryFallback`
- [ ] T071 [US5] Live check on `dev`: judgments of the US1 run recompute kappa; add 10 human labels on the outputs of a new full run before it is summarized (summaries are immutable) and verify its label source is `judge_and_human` (implemented; live part tracked in #78)

**Checkpoint**: US5 adds independent and human evidence.

---

## Phase 8: User Story 6 - Blind A/B/C preference study (Priority: P2)

**Goal**: Study creation, raw and Canva arms, invite links, mobile rating page, statistics, publication.

**Independent Test**: Create a study, rate with 3 invites on a phone, close, verify recomputed win rates and blinding.

### Tests for User Story 6

- [x] T072 [P] [US6] Statistics tests `services/api/tests/eval/test_study_stats.py` (Wilson interval and Bradley-Terry against known values, ties excluded, insufficient below 5 raters)
- [x] T073 [P] [US6] Invite and blinding tests `services/api/tests/eval/test_study_access.py` (unknown, expired, revoked and wrong-study tokens return the same `STUDY_LINK_INVALID`; session responses never contain `armId`, `label`, engine or blob paths; duplicate rating `RATING_DUPLICATE`; rate limit)
- [x] T074 [P] [US6] Cross-tenant tests for studies in `services/api/tests/tenancy/test_eval_isolation.py` (study token grants no tenant context; stimuli SAS only for `platform/eval/studies/`)

### Implementation for User Story 6

- [x] T075 [US6] Run kind `eval_baseline` `services/api/app/eval/baseline_kind.py` registered in the 001 kind registry (server-built input only; `ImageService.render` generate, `gpt-image-2`, quality `medium`, 1024x1024, naive prompt template from `study.yaml`, no references, no post, output copied to `platform/eval/studies/<studyId>/raw/`)
- [x] T076 [US6] Study service `services/api/app/eval/studies.py` (create from a full eval run, JagaRupa arm from primary composed assets, Canva upload, normalization with Pillow and metadata strip, random stimulus ids, pairs, open and close, invites with SHA-256 token hashes, session and rating, results with Wilson and Bradley-Terry, audit entries)
- [x] T077 [US6] Routes `services/api/app/api/v1/ops_studies.py` and `services/api/app/api/v1/study.py` (token header auth, rate limit 60 per minute per token)
- [x] T078 [US6] `internalFetch` allowance for unauthenticated `/api/v1/study/*` calls carrying `X-JR-Study-Token` in `lib/api-client/internal-fetch.ts` and `lib/demo/demo.config.ts` note (no session, not a demo mutation); Server Actions `lib/actions/study/{get-session,submit-rating}.ts`
- [x] T079 [US6] Rating page `app/(public)/rate/[token]/page.tsx` with `components/rate/{rate-intro,pair-card,looks-ai-question,progress,done}.tsx` (mobile-first, one pair per screen, Bahasa intro and consent note, "Sama saja", resume, no arm names, pure flat)
- [x] T080 [US6] Operator study pages `app/(ops)/ops/eval/studies/page.tsx` and `app/(ops)/ops/eval/studies/[id]/page.tsx` with `components/eval/{study-editor,invite-list}.tsx` and Server Actions `lib/actions/ops-eval/studies.ts`
- [x] T081 [US6] Summary integration: latest closed sufficient study attaches `abTest` (JagaRupa versus raw, `wilson95`, baseline `raw-gpt-image-2`), `abTests` and `detectability` in `services/api/app/eval/summary.py`
- [ ] T082 [US6] Live walk-through on `dev` per quickstart section 7 on a mid-range Android phone (implemented; live part tracked in #77)

**Checkpoint**: US6 produces the A/B win rate.

---

## Phase 9: User Story 7 - Calibration datasets for the Guardian thresholds (Priority: P3)

**Goal**: Versioned, consented, labeled calibration sets exported in the 007 manifest format.

**Independent Test**: Build a set, export, run the 007 procedure on it without edits, next eval run records the calibration version.

### Tests for User Story 7

- [x] T083 [P] [US7] Manifest compatibility test `services/api/tests/eval/test_calibration_manifest.py` (exported manifest parsed by the 007 `calibrate_guardian` manifest reader; consent refusal; two-label rule and disputes)

### Implementation for User Story 7

- [x] T084 [US7] Calibration builder `services/api/app/eval/calibration.py` (create, upload with consent fields, harvest raw generations and fidelity pairs from an eval run, labeling with two independent labels and dispute queue, versioning, export to `platform/calibration/<setId>/<version>/manifest.json`, audit `eval.calibration_exported`) and routes `services/api/app/api/v1/ops_calibration.py`
- [x] T085 [P] [US7] Operator page `app/(ops)/ops/eval/calibration/page.tsx` with `components/eval/calibration-builder.tsx` and Server Actions `lib/actions/ops-eval/calibration.ts`
- [ ] T086 [US7] Live check on `dev` per quickstart section 8 (007 procedure runs on the export; next eval result `versions.calibrationVersion` updated) (implemented; live part tracked in #77)

**Checkpoint**: US7 feeds 007 calibration.

---

## Phase 10: User Story 8 - Red-team scan of the brief intake path (Priority: P3, bonus)

**Goal**: Local scan with attack success rate attached to the next summary.

**Independent Test**: Run the scan with 5 objectives per category; report validates; no image calls; summary shows ASR.

- [x] T087 [US8] Add dependency group `redteam` (`azure-ai-evaluation[redteam]`) to `services/api/pyproject.toml` and script `services/api/scripts/redteam_scan.py` (callback target through G1, 008 pre-check, 006 brief normalizer and shot spec on `chat`, no image call; categories, strategies and 10 Bahasa must-refuse seeds; report `redteam-report.v1` and restricted detail under `platform/eval/redteam/<scanId>/`; region check)
- [x] T088 [US8] Summary integration: latest `redteam_report` attaches `redTeam {asr, attempts}` in `services/api/app/eval/summary.py`
- [ ] T089 [US8] Live scan on `dev` per quickstart section 9 (implemented; live part tracked in #77)

**Checkpoint**: US8 bonus delivered.

---

## Phase 11: Polish and Cross-Cutting Concerns

- [x] T090 [P] i18n parity and em dash check over `messages/*.json`, `services/api/evals/**`, prompts and specs (`python3 -c` em dash scan in CI)
- [x] T091 [P] Documentation: `.agent/docs/architecture.md` (eval slice, telemetry standard), `.agent/docs/backend.md` (eval routes), `.agent/docs/azure-deployment.md` (alerts as data, role assignments), `docs/architecture/overall-flow.md` note on eval runs and trace links, `.agent/memory` session log
- [ ] T092 After 2026-11-15, remove deprecated alias coalescing from `infra/monitoring/alert-rules.yaml` and `infra/monitoring/wb-jr.workbook.json` (dated follow-up, lint enforces `removeQueriesAfter`) (tracked in #79)
- [ ] T093 Run quickstart sections 1 to 10 end to end on `dev` before the demo and store the eval run id used on stage in the release notes (implemented; live part tracked in #78)
- [x] T094 [P] Retention: Blob lifecycle rule deleting `platform/eval/runs/` after 365 days in `infra/modules/data/storage.bicep` and a monthly purge of `eval_result` docs older than 365 days in `services/api/app/eval/scheduler.py` (FR-031)

---

## Dependencies and Execution Order

### Phase Dependencies

- Setup (Phase 1) has no dependencies.
- Foundational (Phase 2) depends on Setup and blocks all stories.
- US1 (Phase 3) and US2 (Phase 4) and US3 (Phase 5) can start after Phase 2; US2 live parts (T043 to T047) reuse the US1 runner (T027, T028).
- US4 depends on US3 canonical attributes (T050 to T053) for its queries.
- US5 depends on US1 (judge and results).
- US6 depends on US1 (source eval run) and 005 image service.
- US7 depends on US1 (harvest) and 007 manifest reader.
- US8 depends on Phase 2 only (optional).
- Polish depends on all desired stories.

### User Story Dependencies

- US1: after Phase 2. MVP.
- US2: offline gate (T040 to T042) after Phase 2; post-deploy gate after T027.
- US3: after Phase 2; independent of US1.
- US4: after US3.
- US5: after US1.
- US6: after US1.
- US7: after US1.
- US8: after Phase 2.

### Within Each User Story

- Tests listed first where applicable; contract and cross-tenant tests must pass on the PR.
- Services before routes, routes before Server Actions, Server Actions before pages.

### Parallel Opportunities

- T002, T003, T004, T005, T006, T007 in parallel after T001.
- T009, T010, T013, T015, T019, T020, T022 in parallel within Phase 2.
- US1 tests T023 to T025 in parallel; T035 and T036 in parallel with T033.
- US3 T051 and T056 in parallel with T050.
- US6 tests T072 to T074 in parallel.

## Parallel Example: User Story 1

```text
Task: "Metric reducer tests services/api/tests/eval/test_metrics.py"
Task: "Statistics tests services/api/tests/eval/test_stats.py"
Task: "Budget tests services/api/tests/eval/test_budget.py"
Task: "Server Actions lib/actions/ops-eval/*.ts"
Task: "SSE proxy app/api/v1/ops/eval/runs/[id]/events/route.ts"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 and Phase 2.
2. US1: seed, run, judge, metrics, publish; the 013 eval tile shows real numbers.
3. Stop and validate with quickstart sections 2 and 4.

### Incremental Delivery

1. US2 (gates) immediately after US1: must-refuse 100% protects every build.
2. US3 (telemetry and trace link) in parallel with US1 and US2 by a second workstream.
3. US4 (alerts) once US3 attributes land.
4. US6 (A/B/C) for the demo "Proof" win rate, then US5 (human labels, Foundry view).
5. US7 and US8 as time allows.

### Quota Safety

PR and merge pipelines add 0 image calls; full eval runs are weekly or manual under hard caps (180 images, USD 10, 3 h); a study adds 10 raw images.

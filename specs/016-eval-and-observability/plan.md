# Implementation Plan: Evaluation and Observability

**Branch**: `016-eval-and-observability` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/016-eval-and-observability/spec.md`

## Summary

Two halves in one feature. **Observability**: freeze a versioned telemetry attribute registry (`telemetry-attributes.v1.yaml`) with canonical `jagarupa.*` names (`jagarupa.tenant`, `jagarupa.run`, engine, loop, stage, verdict, rule ids, cost, latency, eval ids; no tier) plus the `image.*` and `gen_ai.*` names we rely on and deprecated aliases; ship a shared span helper (`app/telemetry/`) and a web-side equivalent (`lib/telemetry/`) with W3C propagation in `internalFetch`; migrate the emitters of 003, 008, 010 and doc-08 era names; add a CI attribute lint; record the run trace id at admission and in the 010 asset audit record (additive); add an operator trace view and "Buka trace" in the 013/010 operator audit page; add alert rules as data (`infra/monitoring/alert-rules.yaml`, A9, A10, A2, A14, A16 to A23) deployed by the 002 `alerts.bicep` module to `ag-jr-dev`; update workbook queries to canonical names. **Evaluation**: a new api `eval` slice owns the versioned golden set (`services/api/evals/golden/v1/`, 15 generative + 5 must-refuse UMKM briefs with expected outcomes and consented photos), seeds the dedicated eval tenant `t-jr-eval`, and runs an `EvalRunner` background task inside `ca-jr-api` (single replica, shares the 001 fair queue at background priority and the 005 per-engine limiters) that drives real campaign runs through the normal admission path with a system actor, auto-picks the top candidate, scores each final composed asset with an independent judge (`vision-judge`, `gpt-6-sol` effort `high`, prompt `eval-judge.v1` distinct from Guardian prompts, strict structured output), computes metrics per engine from stored result records, and publishes an `eval_summary` (contract `eval-summary.v1`, minor `1.1` additive) into Cosmos `tenants` partition `_platform` for the 013 eval tile. Triggers: operator area (manual), in-process weekly scheduler (014 dispatcher precedent), and a post-deploy must-refuse suite on new code versions whose gate record the CD workflow polls with its OIDC identity. A PR-level offline must-refuse gate runs the 008 deterministic evaluators and G1 term lists over the must-refuse briefs without Azure. Around it: the blind A/B/C preference study (raw `gpt-image-2` arm via a registered `eval_baseline` run kind, Canva arm upload, invite-link rating page at `/rate/[token]`, Wilson 95% and Bradley-Terry), calibration set builder exporting the 007 manifest, optional Foundry evaluation submission with `kb-model` fallback, and a local red-team scan script.

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/api`; TypeScript 5 with Next.js 16 App Router and React 19; JSON Schema 2020-12, OpenAPI 3.1 and YAML for contracts; KQL for alerts and workbook; Bicep for alert rules.

**Primary Dependencies**: api: existing `azure-monitor-opentelemetry`, `opentelemetry-api/sdk`, MAF `agent_framework.observability`; `azure-cosmos` (aio), `azure-storage-blob` (aio), `openai` client via 001 model client wrapper (deployment `vision-judge`), `pydantic` v2, `pyyaml`, `numpy` (kappa, Wilson, Bradley-Terry MM iterations), `Pillow` (stimulus normalization), study invite tokens are opaque 256-bit random values stored only as SHA-256 hashes (no signing key, no secret, research R9); optional `azure-ai-projects` (Foundry evaluation), optional `azure-ai-evaluation[redteam]` (local scan, dev dependency group `redteam`). Web: `@opentelemetry/api` with Next.js built-in `instrumentation.ts` and `@azure/monitor-opentelemetry` (node), existing design system blocks, next-intl.

**Storage**: Cosmos `jr/tenants` partition `_platform` (new doc types `eval_run`, `eval_gate`, `eval_schedule`, `preference_study`, `rater_invite`, `calibration_set`; `eval_summary` as frozen by 013); Cosmos `jr/runs` partition `t-jr-eval` (normal run, candidate, verdict, composed asset docs of eval runs, plus `eval_result` docs); `jr/audit` `_platform` for eval audit actions; new field `traceId` on `run` docs (all tenants, additive); `ratings` stored as `rating` docs in `jr/tenants` `_platform` with id `rt-<studyId>-<raterId>-<pairId>` (unique by id). Blob `assets` container, non-tenant prefix `platform/eval/` (`golden/<version>/`, `runs/<evalRunId>/results.jsonl`, `studies/<studyId>/stimuli/`, `redteam/<scanId>/`) and `platform/calibration/<setId>/<version>/` (007 location). Golden set source of truth in the repo (`services/api/evals/golden/v1/`), photos in Blob `platform/eval/golden/v1/photos/` with checksums in the manifest.

**Testing**: PR, no Azure: contract tests (all 016 schemas and examples, eval-summary 1.1 validates against the merged schema and 1.0 example still validates, flat lint, OpenAPI snapshot with `eval`, `ops/eval`, `ops/studies`, `ops/calibration`, `ops/traces`, `study` paths, audit record patch, run doc patch, health-config patch, alert rules schema and KQL parameter lint), telemetry attribute lint over api, mcp and web sources, offline must-refuse gate (golden must-refuse briefs through the 008 deterministic evaluators and G1 term list loader), metric reducer tests on recorded eval result fixtures (inputs to pure functions), statistics tests (kappa, Wilson, Bradley-Terry against known values), cross-tenant negative suite with the 001 recording Cosmos double (eval operations never touch seller partitions; seller contexts cannot read `_platform` eval docs or `t-jr-eval`), operator access tests, invite token tests (expired, revoked, wrong study, unknown), i18n parity, em dash check. Live on `dev` only: seeding, one full eval run (manual, weekly), must-refuse suite after deploy, preference study walk-through, alert fire drills; merge e2e unchanged (1 image run, 006).

**Target Platform**: `ca-jr-api` (internal ingress, 1 replica, Indonesia Central), `ca-jr-web` (rating page and operator pages), `ca-jr-mcp` (attribute migration only), `appi-jr-dev` and `log-jr-dev` (alerts, workbook), Foundry project `proj-jr-dev` in East US 2 (judge deployment, optional evaluations and red teaming).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`, MCP server in `services/mcp`, Bicep and monitoring data in `infra/`).

**Performance Goals**: full eval run within 3 hours (SC-001); independent judge p95 under 45 s per asset; summary build under 30 s; rating page first paint under 2 s on 4G and one tap per pair; trace view under 5 s for a run with up to 500 spans; telemetry overhead under 2% of run latency.

**Constraints**: tenant only from the session for tenant surfaces; eval tenant only from server configuration for the runner; operator scope from the 013 signed session flag plus api allowlist; one eval run at a time at background priority; hard budget caps; no image calls in the must-refuse suite or the red-team target; no model call before must-refuse refusal; judge `gpt-6-sol` at `high` only; no tier; no forbidden content in telemetry; flat schemas; Bahasa first; pure flat Fluent 2 UI; no em dashes.

**Scale/Scope**: 8 user stories, 71 FRs; 20 golden briefs; about 30 eval-generated runs per full eval (15 default + 5 per extra engine for up to 3 extra engines) plus 5 refusals; up to 20 raters x 30 pairs per study; 13 alert rules added; about 60 canonical attributes in the registry; 1 new api slice (`eval`), 1 telemetry package, 2 web route groups touched (`(ops)`, public `rate`).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Operator eval pages and the rating page use Server Actions in `lib/actions/ops-eval/` and `lib/actions/study/` via `internalFetch`; the only Route Handler added is `app/api/v1/ops/eval/runs/[id]/events` (SSE progress, proxied with `proxyToBackend`, resumable like run events); browser never calls FastAPI, Cosmos, Blob or App Insights; stimuli and thumbnails are served through short-lived per-blob SAS minted by the api. Eval runs are long work: `POST /api/v1/ops/eval/runs` returns `202 {evalRunId}` and runs as a background task. | Pass |
| II | Tenancy From the Token | Seller surfaces unchanged. Eval runs execute in the dedicated tenant `t-jr-eval` whose `TenantContext` is built server-side from configuration by the system actor `svc-eval` (never from request input), following the 014 dispatcher precedent; operator endpoints accept no tenant id; eval data lives in `_platform` and `t-jr-eval` only; the fair queue gives eval tickets background priority so live tenants are never starved; cross-tenant negative tests cover every eval, study, calibration and trace operation. The trace view is operator-only and returns spans of one run resolved server-side. Justified interpretations in Complexity Tracking. | Pass |
| III | Rules as Data, Code Before Models | Golden set, expected outcomes, metric definitions, targets, budgets, schedule, alert thresholds, attribute registry and judge prompt are versioned data; must-refuse expectations cite 008 rule ids; the PR gate runs the deterministic 008 evaluators (code) before any model; no tier field anywhere (lint forbids `jagarupa.tier`). | Pass |
| IV | Real Product Fidelity (Composite-Back) | Eval runs use the real composite-back path; fidelity pass rate uses 007 deterministic metrics only. The raw `gpt-image-2` baseline arm deliberately skips composite-back as a comparison stimulus; it is never a product output, never stored in a tenant library and never shown on seller surfaces (Complexity Tracking). | Pass (justified) |
| V | Brand Guardian Order | Eval runs keep the Guardian order, loop cap 2 and borderline escalation untouched; the independent judge runs after the run completes, on eval outputs only, and never feeds back into a verdict; runs that exhaust loops count as not compliant; eval outputs are never auto-approved. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Eval outputs follow the Composer. The raw baseline arm has model-drawn text by protocol (doc 20) and is confined to the study (Complexity Tracking). | Pass (justified) |
| VII | Anti AI-Slop by Construction | Slop score and blind A/B/C preference study measure the constitution's anti-slop claim; operator and rating UIs use the Fluent 2 pure flat system with no gradients, sparkle icons or emoji icons; rating copy in natural Bahasa. | Pass |
| VIII | Channel Packs Are the Output Contract | Golden briefs use channels from the channel pack catalog; expected channels are validated against it in CI; stimuli normalization is study-only and does not change export. | Pass |
| IX | Model and Cost Ceilings | Judge uses `vision-judge` (`gpt-6-sol`, `high`) only; Foundry text evaluators fall back to `kb-model` (`gpt-5.6-luna`, the allowed exception) only when GPT-6 is rejected; no Astra, no `max`, no Sol above `high` (config validation reused from 006); eval runs show an estimate before start, record actual usage in `usage_ledger` of `t-jr-eval`, and enforce hard caps (180 images, USD 10, 3 h); baseline images at quality `medium`; per-engine limiters shared. | Pass |
| X | Observability and Auditability | This feature defines the attribute standard, migrates emitters, adds trace ids to runs and audit records, adds alerts to `ag-jr-dev`, and runs the 20-brief golden set with must-refuse 100% enforced at PR, post-deploy and every eval run. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity everywhere; no new secret or key (invite tokens are random values stored hashed); golden and calibration photos are fictional and consent-attested, no customer data; all eval data in Indonesia Central; raters are anonymous (no names, emails or phone numbers), see a consent note, and their links grant no product session; red-team attack texts stay in a restricted Blob prefix; telemetry carries no text, prompts, image bytes or signed URLs; CI identity gets Cosmos read on `tenants` only to poll the gate record. | Pass |
| XII | Bahasa First, i18n From Day One | All operator and rating copy in `messages/{id,en}.json` (`eval.*`, `study.*`, `rate.*`, `trace.*`) from the first commit; rating page mobile-first on the Fluent 2 pure flat system; operator pages desktop-first but usable on phones. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen in Phase 1 (flat schemas, OpenAPI fragment, patches, registry, alert rules); PR runs contract tests, attribute lint, offline must-refuse gate and cross-tenant tests without Azure; eval runs are real-Azure only (no mock mode; recorded fixtures only feed pure reducers); merge e2e unchanged (1 image run); eval runs are separate, budgeted and scheduled off-hours. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, prompts, copy, config and code checked by the repo em dash check; the golden set and judge prompt are included in the check. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; justified interpretations recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/016-eval-and-observability/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (schemas, OpenAPI fragment, registry, alert rules, patches, examples)
├── checklists/          # requirements.md, eval-integrity-and-telemetry.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
contracts/
├── eval/{golden-set.v1,eval-run.v1,eval-result.v1,independent-judgment.v1,preference-study.v1,rating.v1,rater-invite.v1,calibration-set.v1,redteam-report.v1}.schema.json, examples/
├── health/eval-summary.v1.schema.json          # 016 owns; minor 1.1 additive fields merged
├── health/health-config.v1.schema.json         # + optional excludedTenantIds (016 patch)
├── telemetry/{telemetry-attributes.v1.yaml, telemetry-attributes.v1.schema.json}
├── monitoring/alert-rules.v1.schema.json
├── audit/asset-audit-record.v1.schema.json     # + optional run.traceId (016 patch)
├── runs/run.v1.schema.json                     # + optional traceId (016 patch)
└── openapi/api.snapshot.json                   # + eval, ops/eval, ops/studies, ops/calibration, ops/traces, study paths

services/api/
├── app/
│   ├── telemetry/{__init__.py, attributes.py, spans.py, metrics.py, redaction.py}   # canonical helper used by every slice
│   ├── api/v1/{ops_eval.py, ops_studies.py, ops_calibration.py, ops_traces.py, study.py}   # thin routes
│   ├── eval/
│   │   ├── golden.py             # load and validate golden set versions, checksums
│   │   ├── seed.py               # EvalTenantSeeder (brands, products, library ingest via 003)
│   │   ├── context.py            # eval TenantContext from config, system actor svc-eval
│   │   ├── runner.py             # EvalRunner background task: plan, budget, brief loop, pick, collect
│   │   ├── budget.py             # caps: image calls, USD, wall clock
│   │   ├── scheduler.py          # weekly schedule and post-deploy must-refuse trigger (lifespan task)
│   │   ├── collect.py            # EvalResult builder from run, verdicts, composed assets, ledger
│   │   ├── judge.py              # IndependentJudge (vision-judge, eval-judge prompt, strict schema)
│   │   ├── metrics.py            # reducers: compliance, loops, scores, fidelity, refusals, latency, cost
│   │   ├── stats.py              # kappa, Wilson, Bradley-Terry, percentiles
│   │   ├── summary.py            # EvalSummary 1.1 builder, validation, publish, gate record
│   │   ├── foundry.py            # optional Foundry evaluation submit with kb-model fallback
│   │   ├── studies.py            # PreferenceStudy, stimuli, raw baseline kind, invites, results
│   │   ├── baseline_kind.py      # run kind eval_baseline (one raw gpt-image-2 render)
│   │   ├── calibration.py        # CalibrationSetBuilder, labels, 007 manifest export
│   │   ├── traces.py             # TraceViewService (App Insights query by trace id, operator only)
│   │   └── repository.py         # _platform docs and eval_result docs
│   ├── core/queue.py             # 001 FairQueue: + background priority (additive)
│   ├── runs/admission.py         # 001: record traceId on run doc (additive)
│   ├── audit/record_builder.py   # 010: copy run.traceId into sealed record (additive)
│   └── core/errors.py            # + 016 codes
├── evals/
│   ├── golden/v1/{golden-set.yaml, brands/*.yaml, products/*.yaml, photos.manifest.json}
│   ├── prompts/eval-judge.v1.md
│   └── config/{eval.yaml, eval_metrics.yaml, study.yaml}
├── config/golden_briefs.yaml     # removed (006 seed replaced by evals/golden)
├── scripts/{seed_eval_tenant.py, eval_gate_offline.py, eval_gate_wait.py, eval_recompute.py, alert_drill.py, lint_telemetry_attributes.py, redteam_scan.py}
└── tests/{contract,eval,telemetry,tenancy}/, tests/fixtures/eval/

services/mcp/app/telemetry.py     # canonical attribute helper (mirror of api helper, shared registry)

app/
├── (ops)/ops/eval/{page.tsx, runs/[id]/page.tsx, studies/page.tsx, studies/[id]/page.tsx, calibration/page.tsx, labels/page.tsx}
├── (ops)/ops/traces/[runId]/page.tsx
├── (ops)/ops/audit/page.tsx                  # 010 page: + "Buka trace" action
├── (public)/rate/[token]/page.tsx            # rating page (no session)
├── api/v1/ops/eval/runs/[id]/events/route.ts # SSE progress proxy
└── instrumentation.ts                        # Next.js OTel registration (server only)
components/eval/     # eval-run-launcher, budget-card, run-progress, results-table, brief-result-sheet, study-editor, invite-list, label-queue, calibration-builder, trace-timeline
components/rate/     # rate-intro, pair-card, looks-ai-question, progress, done
components/audit/record-detail.tsx            # 010: + trace reference code in Detail (seller) / link (ops)
lib/actions/ops-eval/  # start-run, get-run, list-runs, get-results, pause-schedule, studies, invites, calibration, labels, get-trace
lib/actions/study/     # get-study-for-token, submit-rating
lib/telemetry/{attributes.ts, spans.ts}       # server-side canonical helper for web (attributes.ts generated by scripts/gen-telemetry-attributes.ts)
lib/api-client/internal-fetch.ts              # + traceparent propagation and jr.web span
messages/{id,en}.json  # eval.*, study.*, rate.*, trace.*, errors.*

infra/
├── monitoring/{alert-rules.yaml, wb-jr.workbook.json}   # rules as data; workbook queries canonicalized
├── modules/ops/alerts.bicep                            # loads alert-rules.yaml (loadYamlContent) and creates rules
├── modules/identity/api-roles.bicep                    # + Log Analytics Reader on log-jr-dev for id-jr-api (trace view)
└── modules/identity/ci-roles.bicep                     # + Cosmos data reader on db jr for sp-jr-gh-dev (gate polling)
.github/workflows/{ci.yml, cd.yml}                      # + attribute lint, offline gate (ci); post-deploy gate wait (cd)
docs/deployment/{00-conventions.md, 08-observability-and-operations.md}, .agent/docs/{architecture,backend,azure-deployment}.md
```

**Structure Decision**: Follow the 001 to 015 vertical slices: one new `eval` api slice plus a cross-cutting `telemetry` package that all slices import; operator pages extend the 013 `(ops)` route group; the rating page lives in a new `(public)` group without the authenticated shell. No new container app, Cosmos container or search index; the only new Azure objects are alert rules and two role assignments.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of II: eval runs act for `t-jr-eval` via a system actor with a server-configured tenant context | Scheduled and post-deploy eval runs have no live user request; the runner must drive the real run path | A human-driven eval would not be scheduled or gate deploys; running in the demo tenant would pollute Bu Sari's dashboard |
| Justified interpretation of II and XI: rater invite links grant a study-scoped capability without an Entra or demo session | Doc 20 raters are UMKM sellers and Instagram users with no workforce accounts | Entra guest accounts per rater are slow and collect identities; an external form sends stimuli to a third party; the token grants no tenant, no session and only study stimuli |
| Raw `gpt-image-2` baseline arm skips composite-back (IV) and lets the model draw text (VI) | Doc 20 protocol requires a naive raw-model arm to measure what the pipeline adds | Using a pipeline output as "raw" would not measure anything; the arm is confined to the platform eval store, labeled, never shown to sellers |
| In-process scheduler and runner in the single api replica | Shares the fair queue and per-engine limiters so eval never adds quota pressure beyond one brief; 014 precedent | A Container Apps Job would run a second limiter and compete for image quota with live sellers; a new resource and identity |
| CI identity reads Cosmos (`_platform` gate record) | CD cannot reach the internal api; the gate must block a bad deploy | Making the api public or adding a BFF route for CI would widen the attack surface |
| Operator trace view queries App Insights from the api (Log Analytics reader on `log-jr-dev` for `id-jr-api`) and resolves the run across tenants | "Buka trace" must work without portal access for every operator; bounded by the 010 rule that operators may read audit records read-only and audited, and returns only registry attributes (ids, enums, metrics), never content | Linking only to the Azure portal requires every operator to have portal RBAC; still offered as a secondary link |
| Recorded fixtures in PR reducer, statistics and gate tests | Constitution requires contract and cross-tenant tests on every PR without Azure | Live-only tests would not run on PRs; fixtures only feed pure functions, not a runtime mock mode |

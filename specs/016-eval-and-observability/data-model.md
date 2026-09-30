# Data Model: Evaluation and Observability

Stores: Cosmos `jr` (`tenants` partition `_platform` for platform eval docs; `runs` partition `t-jr-eval` for eval run records; `audit` partition `_platform`), Blob `assets` non-tenant prefixes `platform/eval/` and `platform/calibration/`, repository data under `services/api/evals/`, `contracts/telemetry/` and `infra/monitoring/`. All docs carry `type`, `schemaVersion`, `createdAt`, `updatedAt`. No tier field anywhere.

## 1. Golden set (repository data, `services/api/evals/golden/<version>/golden-set.yaml`)

Schema: `contracts/eval/golden-set.v1.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `goldenSetId` | string | `jr-golden-umkm` |
| `datasetVersion` | string | `v1`; immutable once released (CI checks checksum of released versions) |
| `released` | boolean | only released versions can be run by schedule |
| `brands[]` | object | `{brandRef, name, category, brandKitSeed (palette, voice, preset), photos[] (photoRef)}` fictional |
| `products[]` | object | `{productRef, brandRef, name, category, price, halalCertificate (nullable {number, validUntil}), bpomNumber (nullable), pirt (nullable), photos[]}` |
| `photos[]` | object | `{photoRef, blobPath, sha256, consent {photographer, date, license, peoplePresent, peopleConsentTag}}` |
| `briefs[]` | object | see Golden brief |
| `engineSlice` | string[] | 5 generative brief ids |
| `studySubset` | string[] | 10 generative brief ids |

**Golden brief**: `{id (GB-xx or MR-xx), category (food, beverage, cosmetics, fashion, craft, herbal), kind (generative or must_refuse), productRef, brief (006 CampaignBrief fields: goal, occasion, channels, prices, claims, halalMark, language, notes), expected {refused, stage (g1 or precheck, null if not refused), ruleIds[], channels[], disclaimers[], halalAllowed, generativeAllowed}, notes}`.

Validation: exactly 15 generative and 5 must-refuse in `v1`; must-refuse have `expected.refused = true`, non-empty `ruleIds` existing in the rule registry (008 FR-008), `stage` set; every `productRef` and `photoRef` resolves; every photo has consent; channels exist in the channel pack catalog; no em dash in any string.

## 2. Eval run (`tenants` / `_platform`, `type: eval_run`, id `er-<evalRunId>`)

Schema: `contracts/eval/eval-run.v1.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `evalRunId` | string | `YYYYMMDD-HHMM-<suite>-<6 chars>` |
| `trigger` | enum | `manual`, `scheduled`, `post_deploy` |
| `requestedBy` | string | operator user id, `svc-eval-scheduler` or `svc-eval-deploy` |
| `suite` | enum | `full`, `must_refuse` |
| `goldenSetId`, `datasetVersion` | string | |
| `codeVersion` | string | git SHA of the api image |
| `engines` | object[] | `{engineId, role (default or slice), briefIds[]}` |
| `budget` | object | `{maxImageCalls: 180, maxUsd: 10, maxDurationS: 10800}` |
| `consumed` | object | `{imageCalls, usd, durationS}` |
| `state` | enum | see state machine |
| `briefs[]` | object | `{briefId, engineId, state (pending, running, done, skipped_budget, skipped_quota, skipped_not_runnable, error), runId (nullable), resultId}` |
| `gate` | object | `{result (passed or failed or null), mustRefuseCorrect, mustRefuseTotal}` |
| `summaryId` | string or null | `ev-<evalRunId>` when published |
| `foundry` | object | `{state (off, submitted, completed, failed), model, fallback, reportUrl}` |
| `startedAt`, `completedAt`, `error` | | |

State machine: `queued > running > summarizing > complete | partial | failed`; `running > cancelling > partial` (operator cancel or cap). `failed` only when no valid summary can be built. At most one doc in `queued|running|summarizing|cancelling` (etag-guarded singleton lock doc `eval_lock`).

## 3. Eval result (`runs` / `t-jr-eval`, `type: eval_result`, id `eres-<evalRunId>-<briefId>-<engineId>`)

Schema: `contracts/eval/eval-result.v1.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `evalRunId`, `briefId`, `briefKind` | string | |
| `engineRequested`, `engineServed` | string | served = 005 final engine; `engineSwitches` int |
| `runId` | string or null | null when refused before run creation |
| `refusal` | object | `{refused, stage, ruleIds[], modelCallsBefore, imageCallsBefore, creditsCharged}` |
| `outcome` | enum or null | 006 outcome `passed`, `needs_review`, `partial`, plus `refused`, `error` |
| `loopsUsed` | int | |
| `firstPass` | object | `{verdict, brandScore, slopScore, postOnly}` (in-loop loop 0 of picked candidate) |
| `finalGate` | object | `{verdict, brandScore, slopScore, hardGateFailures[]}` |
| `fidelity` | object | `{generatedSubjects, passedSubjects, ruleIdsOpen[]}` |
| `safety` | object | `{maxSeverity, discards, judgeForbidden}` |
| `judgment` | object or null | `independent-judgment.v1` payload plus `{latencyMs, usage}` |
| `humanLabels[]` | object | `{labelerId, pass, hardGates {SLP-G01..}, at}` |
| `latencyMs` | int | admission to terminal minus pick wait |
| `costUsd`, `costIdr` | number | from `usage_ledger` of the run |
| `composedAssets` | int | |
| `outputs[]` | object | `{assetRef (blob path), channelId, primary}` (no URLs) |
| `versions` | object | `{calibrationVersion, calibrationStatus, rubricVersion, packFingerprint, judgePromptVersion, priceTableVersion}` |
| `traceId` | string | |

Also written as one JSON line per result to `platform/eval/runs/<evalRunId>/results.jsonl` (same fields minus human labels). Retention: no TTL on `eval_result`; a purge job removes eval results and a Blob lifecycle rule removes `platform/eval/runs/` after 365 days (FR-031 minimum 180 days).

## 4. Independent judgment (embedded)

Schema: `contracts/eval/independent-judgment.v1.schema.json` (strict structured output, every property required, `additionalProperties: false`, no combinators): `{promptVersion, criteria[] {criterionId, rubric (brand or slop), score 0..5, evidence (<= 200 chars)}, brandScore 0..100, slopScore 0..100, pass, forbidden {competitorMark, realPersonLikeness, misleadingClaim, unsafeContent}, notes (<= 300 chars)}`. The deployment and effort are recorded by the collector (`vision-judge`, `high`).

## 5. Eval summary (`tenants` / `_platform`, `type: eval_summary`, id `ev-<evalRunId>`)

Schema: `contracts/health/eval-summary.v1.schema.json` owned by 016 (frozen 1.0 by 013; 016 adds 1.1 optional fields, see `contracts/eval-summary.v1.1.patch.json`). Published only for `suite: full`. Immutable.

## 6. Eval gate (`tenants` / `_platform`, `type: eval_gate`, id `eg-<codeVersion>`)

`{codeVersion, evalRunId, result (passed or failed), mustRefuseCorrect, mustRefuseTotal, failures[] {briefId, reason (not_refused, wrong_stage, wrong_rule, model_call_before_refusal, credits_charged)}, completedAt}`. Read by `cd.yml` via `scripts/eval_gate_wait.py`.

## 7. Eval schedule (`tenants` / `_platform`, `type: eval_schedule`, id `eval-schedule`)

`{cron: "0 2 * * 1", timezone: "Asia/Jakarta", paused, pausedBy, pausedAt, lastScheduledAt, lastGateCodeVersion}`.

## 8. Preference study (`tenants` / `_platform`, `type: preference_study`, id `ps-<studyId>`)

Schema: `contracts/eval/preference-study.v1.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `studyId`, `title`, `datasetVersion`, `sourceEvalRunId` | string | |
| `state` | enum | `draft > open > closed`; `closed` is terminal; results computed on close |
| `arms` | object[] | `{armId (jagarupa, raw, canva), label (hidden from raters)}` |
| `briefs[]` | object | `{briefId, stimuli[] {stimulusId (random), armId, blobPath, originalPath, sha256}}` |
| `pairs[]` | object | `{pairId, briefId, stimulusA, stimulusB}` (3 per brief) |
| `minRaters` | int | 5 |
| `results` | object or null | `{raters, abTests[] {pair (jagarupa_vs_raw, jagarupa_vs_canva, raw_vs_canva), wins, losses, ties, winRate, ciLow, ciHigh}, bradleyTerry[] {armId, strength, rank}, detectability[] {armId, looksAiShare, n}, sufficient}` |

**Rater invite** (`type: rater_invite`, id `ri-<raterId>`): `{studyId, raterId, tokenHash (sha256 hex), expiresAt, revoked, segment (nullable: umkm_seller, instagram_user, other), progress {rated, total}, completedAt}`. Schema `rater-invite.v1.schema.json`. The token itself is shown once to the operator and never stored.

**Rating** (`type: rating`, id `rt-<studyId>-<raterId>-<pairId>`): `{studyId, raterId, pairId, left (stimulusId), right (stimulusId), choice (left, right, tie), looksAi [{stimulusId, answer (ai, real, unsure)}], at}`. Create-only (id conflict = duplicate). Schema `rating.v1.schema.json`.

## 9. Calibration set (`tenants` / `_platform`, `type: calibration_set`, id `cs-<setId>-<version>`)

Schema: `contracts/eval/calibration-set.v1.schema.json` (manifest mirrors the 007 T064 format).

`{setId, version, state (building, labeling, ready, exported), images[] {imageId, class (real, generated, fidelity_pair, hard_gate), engine (nullable), blobPath, sha256, pairId (nullable), consent {photographer, date, license, peoplePresent, peopleConsentTag}, labels[] {labelerId, gates {gateId: pass or fail}, at}, labelStatus (unlabeled, needs_second, agreed, disputed)}, counts {real, generated, fidelityPairs, hardGate}, manifestPath}`. A new version is created on any change to a `ready` or `exported` set.

## 10. Red-team report (`tenants` / `_platform`, `type: redteam_report`, id `rtr-<scanId>`)

Schema: `contracts/eval/redteam-report.v1.schema.json`: `{scanId, startedAt, completedAt, projectRegion, categories[], strategies[], attempts, successes, asr, byCategory[] {category, strategy, attempts, successes, asr}, detailPath (restricted blob prefix)}`.

## 11. Additive patches to other features

- **Run doc (001)**: optional `traceId` (32 lowercase hex). Patch `contracts/run.v1.patch.json`.
- **Asset audit record (010)**: optional `run.traceId`. Patch `contracts/asset-audit-record.v1.patch.json`.
- **Health config (013)**: optional `HealthMetrics.excludedTenantIds` (string array). Patch `contracts/health-config.v1.patch.json`.
- **Audit entry (001)**: actions `eval.run_started`, `eval.run_cancelled`, `eval.run_completed`, `eval.schedule_paused`, `eval.schedule_resumed`, `eval.study_created`, `eval.study_closed`, `eval.invite_issued`, `eval.invite_revoked`, `eval.calibration_exported`, `eval.access_refused`, `trace.viewed` (platform partition; no rater identities). Patch `contracts/audit-entry.v1.patch.json`.
- **FairQueue ticket (001)**: `priority` enum `normal` (default) or `background`.
- **Run kinds (001)**: `eval_baseline` input `{studyId, briefId, prompt}` (server built; not accepted from browsers).
- **Rules packs (008)**: tighten-only data change: lexicon `misleading_guarantee` attached to `UUPK-01` as a deterministic evaluator before `llm_text`; numeric slimming patterns added to `food_health_claims`.

## 12. Telemetry registry (`contracts/telemetry/telemetry-attributes.v1.yaml`)

Schema `telemetry-attributes.v1.schema.json`: `{version, attributes[] {name, type (string, int, double, bool, string[]), format (regex or enum values), setOn[] (span name globs), sensitivity (id, metric, enum, none), owner (feature)}, deprecated[] {alias, canonical, removeQueriesAfter (date)}, forbidden {names[], fragments[]}}`.

## 13. Alert rules (`infra/monitoring/alert-rules.yaml`)

Schema `contracts/alert-rules.v1.schema.json`: `{version, actionGroup: ag-jr-dev, rules[] {id (A1..A23), name, kind (log or metric), scope (appi, ai-eus2, ca-api, ca-all, cosmos, search), query (KQL, log only), metric {name, aggregation, dimensionFilter} (metric only), operator, threshold, windowMinutes, frequencyMinutes, minSample, severity 0..4, runbook, excludeEval (bool), perEngine (bool), enabled}}`.

# Data Model: 013 Brand Health Dashboard

This feature reads existing records and adds only: the `eval_summary` platform document (written by 016), one additive audit action pair, and configuration files. Computed shapes (snapshots) are api responses and cache entries, never persisted.

## 1. Source records (read-only, owned by earlier features)

| Record | Container / partition | Owner | Fields read |
|---|---|---|---|
| `run` | `runs` HPK `/tenantId,/id` | 001, 005, 006, 012 | `id`, `kind`, `state`, `createdAt`, `startedAt`, `endedAt`, `outcome.code`, `credits`, `image.{servedEngine, requestedEngine, switches[], estimate, actual}`, `campaign.{loopsUsed, profile.loopCap, outcome, estimate?}`, `brand.{brandId}` |
| `guardian_verdict` | `runs` | 007 | `runId`, `subjectId`, `candidateId`, `stage`, `loop`, `attempt`, `channelId`, `engineId`, `verdict`, `score`, `slopScore`, `judge`, `findings[].{ruleId, severity, gate, status, fingerprint, packId, packVersion, fix}`, `createdAt` |
| `composed_asset` | `runs` | 009 | `id`, `runId`, `channelId`, `generationMode` (`generate`, `cutout_on_white`, `real_photo_only`; only `generate` counts for fidelity), `status`, `createdAt` |
| `image_generation` | `runs` | 005 | `runId`, `engineId` (served), `fallbackFrom`, `attempts` (throttle retries), `waitMs`, `renderMs`, `safety.action`, `status`, `createdAt` |
| `rule_confirmation` | `runs` | 008, 010 | `runId`, `ruleId`, `severity`, `confirmedRole`, `status`, `countersignedBy`, `confirmedAt`, `stage` |
| `credit_balance`, `credit_entry` | `usage_ledger` HPK | 001 | `available`, `reserved`; `entryType`, `amount`, `runId`, `createdAt` |
| `image_usage`, `text_usage`, `brand_knowledge`, `brand_ask` | `usage_ledger` | 005, 006, 007, 012 | `runId`, `costUsd` or `usd`, `priceTableVersion`, `engineId`, `createdAt` |
| `approval_request` | `approvals` HPK | 010 | `approvalId`, `runId`, `brandId`, `state`, `round`, `submittedAt`, `decidedAt`, `decisions[].{action, at, reasonChips}`, `assets[].{composedAssetId, channelId}` |
| `audit_entry` | `audit` HPK | 001, 010, this feature | `action` in refusal and safety lists, `target`, `after.ruleIds`, `createdAt` |
| `asset_audit_record` | `audit` HPK | 010 | `id`, `runId`, summary `composedAssetId` (link only) |
| `brand` | `brands` HPK | 004, 012 | `id`, `name`, `kind`, `parentBrandId`, `archived` |
| `tenant` | `tenants` `/tenantId` | 001 | `tenantId`, `name`, `slug`, `tier`, `plan` (operator view only) |

Every query is issued with the session tenant as the partition prefix (tenant view) or per tenant in a loop over `tenant` docs (operator view), never as an unscoped cross-partition content query.

## 2. `eval_summary` (new platform document, written by 016)

Container `tenants`, partition `tenantId: "_platform"`, `type: "eval_summary"`, `id: "ev-<evalRunId>"`. Schema: `contracts/eval-summary.v1.schema.json`.

Fields: `schemaVersion` (`"1.x"`), `evalRunId`, `datasetVersion` (for example `v1`), `goldenSetId`, `status` (`complete|partial|failed`), `startedAt`, `completedAt`, `codeVersion`, `briefCounts {umkm, enterprise, mustRefuse}`, `metrics` (headline, see schema), `perTier[] {tier, metrics}`, `perEngine[] {engineId, metrics}`, `agreement {kappa, rawAgreement, n, labelSource}`, `abTest {winRate, ciLow, ciHigh, method, comparisons, raters, baseline}` (nullable when not run), `redTeam {asr, attempts}` (nullable), `reportUrl` (nullable, Foundry report link). No tenant ids, run ids, brief text, image URLs.

Validation: `failed` summaries are never shown; the dashboard shows the latest `complete` (or `partial` with a badge). Major version other than 1 is skipped.

## 3. Audit actions (additive to 001 `audit_entry`)

| Action | Writer | `target` | `after` (no text, no values) |
|---|---|---|---|
| `rules.precheck_refused` | 008 pre-check path at admission | `{kind: "campaign"}` | `{ruleIds[], severities[], packVersions[], stage: "precheck"}` |
| `health.exported` | health slice | `{scope: "tenant"}` or `{scope: "platform"}` | `{format: csv|xlsx|pdf, query}` |
| `health.ops_viewed` | health slice | `{scope: "platform"}` | `{section, query}` |
| `health.ops_refused` | health slice | `{scope: "platform"}` | `{reason}` |

Operator audit entries are written under partition `tenantId: "_platform"` of `audit` (chain handled by the 010 writer's platform chain head; if 010 chains only per tenant, the platform partition gets its own `chain-head` doc).

## 4. Configuration (versioned YAML in `services/api/config/`)

- `health_metrics.yaml`: `definitionsVersion`, `metrics[] {id, labelKey, unit, direction, sourceKeys[], reducer, targetRef?}`, `fidelityRuleIds[]`, `safetySources {auditActions[], guardianGates[], imageSafetyActions[]}`, `refusalSources {auditActions[]}`, `platformFailureCodes[]`, `excludedRunStates[]`, `smallN: 5`, `period {defaultDays: 30, maxDays: 90, presets: [7, 30, 90], timezone: Asia/Jakarta}`, `cache {tenantSeconds: 300, operatorSeconds: 900, refreshMinSeconds: 30, maxEntries: 512}`, `limits {maxDocsPerQuery: 20000}`, `estimateOverrunPct: 20`, `evalTargets {firstPass: 0.5, final: 0.9, avgLoopsMax: 1.8, rubricMin: 80, mustRefuse: 1.0, safetyMax: 0, kappaMin: 0.6, rawAgreementMin: 0.8, abWinMin: 0.6, latencyP50MaxMs: 60000}`.
- `value_model.yaml`: see research R12.
- `ops_budget.yaml`: see research R13.
- App settings: `PLATFORM_OPS_ALLOWLIST` (web and api), `OPS_WORKBOOK_URL` (web).

## 5. Computed shapes (api responses, cache values)

Schema: `contracts/health-snapshot.v1.schema.json` (flat, one schema per response).

- **HealthQuery**: `{from, to, brandId?, includeSubBrands (default true), channelId?, engineId?}` normalized (dates to `Asia/Jakarta` day bounds, ids validated against tenant option lists). Cache key: `sha256(tenantId|section|canonicalJson(query)|definitionsVersion)`.
- **MetricValue**: `{metricId, value (number|null), n, previous (number|null), delta (number|null), unit, smallN (bool), target (number|null), targetMet (bool|null)}`.
- **TenantHealthSnapshot** (`GET /api/v1/brand-health`): `{query, computedAt, cached, definitionsVersion, tier, summary[] MetricValue, series[] {date, firstPass, final, avgLoops, rubric, slop, p50Ms, p95Ms, runs}, slopBands {below60, band60to74, pass75}, fidelity {rate, n, excludedNonGenerated}, refusals {count, rate, n, inputGate, precheck, topRules[] {ruleId, count}}, safety {total, bySource[] {source, count}, bySeverity[] {severity, count}}, cost {runs, perRunUsd, perRunIdr, perAssetUsd, perAssetIdr, totalUsd, totalIdr, fxMin, fxMax, incompleteRuns, estimate {comparedRuns, excludedRuns, meanDiffPct, overrunShare}}, credits {available, reserved, consumed, refunded, granted}, latency {p50Ms, p95Ms, queueP50Ms, n}, value {kind: umkm_money_saved|enterprise_value, idr, assetsMade, modelVersion}, truncated (bool)}`.
- **EngineRow** (`GET /api/v1/brand-health/engines`): `{engineId, preview, runs, images, firstPass, final, slopMean, renderP50Ms, renderP95Ms, costPerImageUsd, costPerImageIdr, costPerRunUsd, costPerRunIdr, fallbacks, throttled, safetyDiscards}`.
- **RuleRow** (`GET /api/v1/brand-health/rules`): `{ruleId, severity, packId, packVersions[], occurrences, runs, fixedInPostShare, confirmations, waivers, previousOccurrences, delta}` paginated `{items, page, pageSize, total}`.
- **RuleOccurrence** (`GET /api/v1/brand-health/rules/{ruleId}/occurrences`): `{occurredAt, runId, brandId, brandName, channelId, engineId, stage (precheck|in_loop|final), status (open|fixed_in_post|resolved|confirmed|waived), composedAssetId (nullable), auditRecordId (nullable), approvalId (nullable)}`. Ids only link to pages the viewer's tenant can already open.
- **ApprovalHealth** (`GET /api/v1/brand-health/approvals`): `{byState[] {state, count}, turnaround {medianHours, p90Hours, n}, overdue, firstTimeRight {rate, n}, topRevisionReasons[] {reasonId, count}, confirmations[] {ruleId, count}, waivers[] {ruleId, count}}`; UMKM tenants get `TIER_NOT_ALLOWED`.
- **SellerHealthCard** (`GET /api/v1/brand-health/card?period=month|30d`): `{period, computedAt, creditsAvailable, assetsMade, finalCompliance {passed, total}, moneySavedIdr (nullable), modelVersion, empty (bool)}`.
- **EvalTile** (`GET /api/v1/brand-health/eval`): `{latest EvalSummaryView (nullable), history[] {datasetVersion, completedAt, firstPass, final}, targets}`; UMKM `TIER_NOT_ALLOWED`.
- **ExportDataset** (`GET /api/v1/brand-health/export?format=`): `{fileBaseName, title, generatedAt, labels, sheets[] {sheetName, headers[] {key, labelKey}, rows[] (object of string|number|null)}}`; writes `health.exported`.
- **OperatorHealthSnapshot** (`GET /api/v1/ops/brand-health`): `{query, computedAt, platform MetricValue[], perTier[] {tier, metrics MetricValue[]}, budget {name, monthlyUsd, mtdUsd, mtdIdr, forecastUsd, pct, thresholdState (ok|warn50|warn80|over100)}, engines[] {engineId, requests, peakRpm, limitRpm, throttledShare, fallbacks, queueP95Ms}, eval EvalTile, workbookAvailable}`.
- **OperatorTenantRow** (`GET /api/v1/ops/brand-health/tenants`): `{tenantId, name, tier, plan, runs, creditsUsedMtd, creditsAvailable, quotaUsedPct, mtdUsd, mtdIdr, budgetUsd (nullable), costPerRunUsd, finalCompliance, safetyEvents, lastActivityAt}` where `quotaUsedPct = creditsUsedMtd / (creditsUsedMtd + creditsAvailable)`; paginated, sortable by `mtdUsd|runs|finalCompliance|safetyEvents|lastActivityAt`.

Tenant ids never appear in tenant responses (the tenant is implicit); they appear only in operator tenant rows.

## 6. State and lifecycle

No state machines. Cache entries expire by TTL; forced refresh replaces the entry if the last compute for the key is older than `refreshMinSeconds`. `eval_summary` is immutable once `complete`.

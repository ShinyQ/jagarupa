# Data Model: Brand Guardian and Slop Detector

Entities, configuration and rules for [plan.md](plan.md). Reuses 001 (TenantContext, runs, usage ledger, audit, blob path helper), 003 (LibraryAsset, cutouts), 004 (Resolved Brand, UMKM rubric v1, pass 75, loop cap 2), 005 (generation record, safety result, provenance) and 006 (Candidate, CompositeRecord, ShotSpec, GuardianVerdict v1, CopyPack, hooks). Field names are camelCase in api and contracts; YAML keys follow the section 12 snake_case where they mirror the rubric.

## 1. Guardian verdict (Cosmos `jr/runs`, type `guardian_verdict`)

Key: `/tenantId`, `/id` with `id = gv-<runId>-<subjectId>-<stage>-<attempt>`. `subjectId` is the candidate id (`cand-...`) in-loop or the composed asset id (`ca-...`, from the Composer) at the final stage.

| Field | Type | Rules |
|---|---|---|
| `tenantId` | string | from TenantContext only |
| `id`, `type` | string | `type = guardian_verdict` |
| `runId`, `subjectId`, `candidateId` | string | `candidateId` equals `subjectId` in-loop; the source candidate at final |
| `stage` | `in_loop` or `final` | |
| `loop` | int 0..2 | from 006 (loop cap 2) |
| `attempt` | int 1..2 | final stage: 2 after re-compose |
| `channelId` | string or null | final stage only |
| `engineId` | string | engine that served the candidate (thresholds) |
| `verdict` | GuardianVerdict v1 plus 007 fields | see contracts |
| `firstPass`, `finalJudge` | VisionJudgment or null | both stored when run |
| `metrics` | object | raw code metrics per check id (numbers only) |
| `judgeWarnings` | array | dropped findings, contradictions (internal) |
| `usage` | array | per call: deployment, effort, tokens, USD |
| `versions` | object | rubric id and version, Slop definition version, packs, calibration version and status, gate catalog version |
| `createdAt`, `durationMs` | | |

Idempotency: a create with an existing id returns the stored doc (FR-050).

## 2. Finding (inside verdict)

006 fields (`ruleId`, `severity`, `fix`, `targetAgent`, `messageKey`, `params`, `region`, `evidenceRef`, `verified`, `fixHint`, `evidence`, `shotSpecFields`) plus 007 optional fields:

| Field | Values |
|---|---|
| `checkId` | check that produced it (for example `SLP-C09`); equals `ruleId` for gate-only findings |
| `gate` | `brand`, `slop`, `safety`, `channel` |
| `method` | `code`, `text`, `vision` |
| `criterionId` | rubric or slop criterion id |
| `needsReview` | boolean (Content Safety severity 2, judge unavailable) |
| `status` | `open`, `fixed_in_post`, `resolved` (set by report projection from later verdicts) |

Region: normalized `[x, y, w, h]` in 0..1, clamped; findings without a region are listed only.

## 3. Vision judgment

| Field | Rules |
|---|---|
| `role` | `first_pass` or `final` |
| `deployment`, `model`, `modelVersion`, `effort` | `chat`/`gpt-6-luna`/`xhigh` or `vision-judge`/`gpt-6-sol`/`high`; fallback `chat-fallback`/`gpt-6-sol`/`high` |
| `status` | `ok`, `repaired`, `fallback`, `failed` |
| `criteria` | array of `{criterionId, rubric, score 0..5, note}` for applicable vision criteria |
| `findings` | array of `{ruleId, severity, region, evidence, fix, fixHint, shotSpecFields}` |
| `latencyMs`, `usage` | |

Validation: findings with rule ids outside the supplied catalog or routes not allowed for the rule are dropped to `judgeWarnings`.

## 4. Composed asset input (from the Composer, 009)

`{composedAssetId, candidateId, channelId, width, height, assetRef, approvedCopy: [{role, text}], requiredDisclaimers: [{ruleId, text}], layout: [{role, box, text, fontPx, contrast}], logoBox, productPlacements: [{skuClusterId, box, cutoutRef, gradeRecipeId}], gradeRecipe, safety: {worstSeverity, categories, analyzedAt} or null}`. Roles: `headline`, `subhead`, `price`, `cta`, `footer`, `disclaimer`, `badge`, `halal_mark`, `logo`. Boxes normalized.

## 5. Output fingerprints (Cosmos `jr/brands`, type `output_fingerprints`)

Key `/tenantId`, `/id` with `id = ofp-<brandId>`. `entries`: up to 30 `{candidateRef, runId, phash (hex 16), embedding (base64 float16, 1024), centroid [x, y], centered bool, createdAt}` newest first; etag on update; appended once per run for the returned candidate.

## 6. Slop Detector definition (`services/api/config/slop_detector.yaml`)

`{id: slop-detector, version, effective_date, scoring {scale, formula, pass_threshold: 75, refine_band: [60, 74], min_criterion_ratio: 0.6}, evaluation_order, criteria [{id, weight, method, checks, stages, scoring_guide}], checks [{id, method, stages, conditions, metric, thresholdRef, severity, fix, target_agent, fix_hint_key, gates}], hard_gates [{id, method, checks, fix}], banned_phrases_ref}`. Criteria weights: `texture_realism` 20, `color_and_grade` 15, `light_and_physics` 15, `composition_and_variety` 15, `local_authenticity` 15, `product_and_artifacts` 10, `copy_voice` 10 (final only). Gates: `SLP-G01` (checks `SLP-C07`, regenerate), `SLP-G02` (`SLP-C09`, post), `SLP-G03` (`SLP-V02`, regenerate).

Stage map for Slop checks: in-loop `SLP-C01` to `SLP-C05`, `SLP-C07` (base variant), `SLP-C08`, `SLP-C09`, `SLP-C10`, `SLP-C11`, `SLP-C12`, `SLP-V01` to `SLP-V06`, `SLP-V08` to `SLP-V10`; final `SLP-C01`, `SLP-C02`, `SLP-C03`, `SLP-C05`, `SLP-C06`, `SLP-C07` (composed variant), `SLP-C09` (structural), `SLP-C11` (text zone now holds typeset text: skipped), `SLP-T05` to `SLP-T08`, `SLP-V01`, `SLP-V03`, `SLP-V09`, `SLP-V10`. `SLP-C06` is final-only (grain is added in post). `SLP-V07` never applies.

## 7. Calibration file (`services/api/config/guardian_calibration.yaml`)

`{version, status: uncalibrated|calibrated, provenance {setId, date, operator, reportRef}, judge {borderlineMargin: 8}, ocr {minConfidence: 0.5, minLength: 2, strayRatio: 0.85, disclaimerRatio: 0.97}, checks {<checkId>: {<param>: value}}, engines {<engineId>: {checks {<checkId>: {<param>: value}}}}}`. Initial values: doc 20 section 3 and doc 19 section 2.5 (for example `SLP-C02.maxClipShare: 0.06`, `SLP-C09.phashMax: 8`, `SLP-C09.ssimMinComposited: 0.90`, `SLP-C09.ssimMinRendered: 0.80`, `SLP-C09.deltaEMax: 4`, `SLP-C09.cosineMin: 0.85`, `SLP-C09.labelRatioMin: 0.9`, `SLP-C08.cosineMax: 0.92`, `SLP-C08.phashMin: 10`, `SLP-C11.edgeMax: 0.04`, `SLP-C11.lumStdMax: 18`, `BRD-PAL-01.deltaE: 12`). Resolution order: engine override > check value > definition default.

## 8. Gate evaluator catalog (`services/api/config/guardian_gates.yaml`)

`{version, criteriaStages {<criterionId>: [in_loop, final] or [final]}, gates [{id, evaluator: code|rules_hook|vision|delegated, checks, stages, conditions, owner}]}`. Delegated owners (enum `003`, `008`, `009`, `010`): for example consent tags for people photos to 003 and seller approval before export to 010. Seeded for the UMKM template gates (`PROD-01`, `PROD-02`, `HAL-01`, `REG-SAFE-01`, `REG-AI-03`, `CH-MAIN-01`), category gates (for example `BPOM-FOOD-01`) and the Slop gates; no bank or enterprise gates.

## 9. Aggregation rules

1. Resolve applicable criteria, checks and gates for stage and conditions; apply calibration (engine overrides) and uncalibrated caps (non-gate code checks at most MINOR).
2. Code criteria scores: all checks pass 5; worst open finding MINOR 3, MAJOR 2, BLOCKER 0 (unless the criterion defines `score_map`). Vision criteria from the deciding judgment. Mixed criteria: minimum of code-derived and vision scores.
3. `brandRaw = sum(w_i * s_i / 5) * 100 / sum(w_i)` over applicable brand criteria (null if none); `slop` likewise over slop criteria.
4. Gate results: `fail` if any deciding check failed; `not_evaluated` if no evaluator; `not_applicable` by conditions; `delegated` by catalog.
5. Safety: worst severity 0 none; 2 `REG-SAFE-01` MAJOR, fix `none`, `needsReview`; 4+ BLOCKER.
6. Verdict: `fail` if a gate failed with route not `post`, or an open BLOCKER with route `regenerate` or `none`, or `slop < 60`; else `pass` if no gate `fail` or `not_evaluated`, no open BLOCKER, `brandRaw` null or at least `pass_threshold` with every applicable criterion at least `min_criterion_ratio`, `slop >= 75`, and no `needsReview`; else `refine`.
7. `score = 0` if a gate failed with a non-post route; else `brandRaw` (or `slop` when `brandRaw` is null). `rawScore = brandRaw`.
8. Routes suggested (006 decides): any `regenerate` finding and loops left: `art_director`; no `regenerate` finding and at least one open `post` finding: `copywriter_post` in-loop; at final `composer_recompose` (first attempt only, and only when no open BLOCKER is routed `none`); otherwise `copywriter` (in-loop) or finish (final).

## 10. Escalation rules

Inputs: `margin` (calibration file, else `JUDGE_BORDERLINE_MARGIN` 8), first-pass brand and slop scores, pass marks, vision gate failures. The policy is fixed to borderline at both stages; no mode, profile value or tier is read.

- Code short-circuit (regenerate gate failed): no vision phases.
- Borderline: escalate if `abs(brandRaw - pass) <= margin` or `abs(slop - 75) <= margin` or a vision-decided gate failed.
- Judge failure path: repair once, fallback once; still failed: verdict at most `refine`, `GRD-JUDGE-01` INFO.

## 11. Report projection (`guardian-report.v1`)

Built on read from `guardian_verdict` docs of the run, ordered by stage, loop, attempt: per verdict the extended verdict, criteria rows, gates rows, findings with `status` (a finding is `fixed_in_post` when a later final verdict for the same candidate no longer has it and a post fix for it was applied, `resolved` when a later loop verdict no longer has it), evidence refs, judges, versions; plus a `fidelity` block per product (`origRef`, `candRef`, metrics, outcome).

## 12. State of a Guardian evaluation

`requested -> code -> (short_circuit | text) -> vision_first -> (vision_final | aggregated) -> aggregated -> stored -> emitted`. On cancel: stop before the next phase; no `emitted`. On restart: stored verdict returned if present.

## 13. Guardian-owned rule ids

`SLP-C01` to `SLP-C12`, `SLP-T05` to `SLP-T08`, `SLP-V01` to `SLP-V10`, `SLP-G01` to `SLP-G03`, `BRD-PAL-01`, `BRD-PAL-02`, `GRD-JUDGE-01` (judge unavailable), `GRD-OCR-01` (OCR unavailable), `GRD-GATE-01` (gate not evaluated), `GRD-EMB-01` (embeddings unavailable, INFO). `REG-SAFE-01` is evaluated here; its message keys are owned here for the image case.

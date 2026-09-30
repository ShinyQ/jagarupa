# Contracts: 016 Evaluation and Observability

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` tree checked by CI on every pull request without Azure. All JSON Schemas are flat (no combinators); nullable fields use type arrays.

| File | Repo location | CI check |
|---|---|---|
| [golden-set.v1.schema.json](golden-set.v1.schema.json), [examples/golden-set.v1.excerpt.yaml](examples/golden-set.v1.excerpt.yaml) | `contracts/eval/` | every golden set version validates; 15 generative + 5 must-refuse in `v1`; rule ids exist in the 008 registry; channels exist in the 009 catalog; photos have consent; released versions checksum-locked |
| [eval-run.v1.schema.json](eval-run.v1.schema.json) | `contracts/eval/` | pydantic model round-trip |
| [eval-result.v1.schema.json](eval-result.v1.schema.json), [examples/eval-result.GB-01.example.json](examples/eval-result.GB-01.example.json), [examples/eval-result.MR-02.example.json](examples/eval-result.MR-02.example.json) | `contracts/eval/` | examples validate; no URL or text fields besides bounded evidence |
| [independent-judgment.v1.schema.json](independent-judgment.v1.schema.json), [examples/independent-judgment.example.json](examples/independent-judgment.example.json) | `contracts/eval/` | strict-mode compatible (all properties required, `additionalProperties: false`) |
| [eval-gate.v1.schema.json](eval-gate.v1.schema.json), [examples/eval-gate.example.json](examples/eval-gate.example.json) | `contracts/eval/` | example validates |
| [eval-summary.v1.1.patch.json](eval-summary.v1.1.patch.json), [examples/eval-summary.v1.1.example.json](examples/eval-summary.v1.1.example.json) | merged into `contracts/health/eval-summary.v1.schema.json` (016 owns) | 1.1 example and the 013 1.0 example both validate against the merged schema; only optional properties added |
| [preference-study.v1.schema.json](preference-study.v1.schema.json), [rater-invite.v1.schema.json](rater-invite.v1.schema.json), [rating.v1.schema.json](rating.v1.schema.json) | `contracts/eval/` | pydantic round-trip; study session response never contains `armId` or `label` |
| [calibration-set.v1.schema.json](calibration-set.v1.schema.json) | `contracts/eval/` | exported manifest validates against the 007 calibration manifest reader |
| [redteam-report.v1.schema.json](redteam-report.v1.schema.json) | `contracts/eval/` | pydantic round-trip |
| [telemetry-attributes.v1.yaml](telemetry-attributes.v1.yaml), [telemetry-attributes.v1.schema.json](telemetry-attributes.v1.schema.json) | `contracts/telemetry/` | registry validates; names unique; no forbidden names; attribute lint over api, mcp and web sources |
| [alert-rules.v1.schema.json](alert-rules.v1.schema.json), [alert-rules.catalog.md](alert-rules.catalog.md) | `contracts/monitoring/`, data in `infra/monitoring/alert-rules.yaml` | YAML validates; KQL references only registry attributes; no tier; every rule has a runbook |
| [run.v1.patch.json](run.v1.patch.json), [asset-audit-record.v1.patch.json](asset-audit-record.v1.patch.json), [health-config.v1.patch.json](health-config.v1.patch.json), [audit-entry.v1.patch.json](audit-entry.v1.patch.json) | merged into the 001, 010, 013 contracts | merged schemas still validate every existing example |
| [openapi.eval.yaml](openapi.eval.yaml) | merged into `contracts/openapi/api.snapshot.json` | OpenAPI diff, flat lint |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py`, `messages/{id,en}.json` | every code has id and en messages |

Service interfaces (Python, `services/api/app/eval/`):

- `GoldenSetRepository.load(version) -> GoldenSet`, `.latest_released() -> GoldenSet`
- `EvalTenantSeeder.seed(golden: GoldenSet) -> SeedReport`
- `EvalRunner.start(suite, dataset_version, trigger, requested_by) -> EvalRun` (raises `EVAL_RUN_ACTIVE`), `.cancel(eval_run_id)`
- `IndependentJudge.score(asset_ref, brief_facts, rubric, slop_criteria) -> IndependentJudgment | None`
- `EvalMetrics.compute(results: list[EvalResult], config) -> SummaryMetrics` (pure)
- `EvalSummaryPublisher.publish(eval_run, metrics, study, redteam) -> EvalSummary` (validates, writes, emits `jr.eval.run`)
- `MustRefuseGate.evaluate_offline(golden, packs, g1_terms) -> GateReport` (pure, used by the PR gate)
- `PreferenceStudyService.create / generate_baseline / upload_canva / open / issue_invites / revoke / session_for_token / rate / close`
- `CalibrationSetBuilder.create / add_image / harvest / label / export`
- `TraceViewService.for_run(run_id) -> RunTrace` (operator scope)

Telemetry helper (`services/api/app/telemetry/`, mirrored in `services/mcp` and `lib/telemetry/`): `jr_span(name, **attrs)`, `set_canonical(span, **attrs)`, `record_cost(span, usd, source)`, `mark_eval(span, eval_run, golden_brief)`.

# Quickstart: Evaluation and Observability (validation guide)

Everything runs against the real `dev` environment (no mock mode). Contracts: [contracts/README.md](contracts/README.md). Data: [data-model.md](data-model.md).

## 0. Prerequisites

- `dev` deployed by 002 with features 001 to 014; you are on the 013 platform operations allowlist (Entra ID).
- App settings on `ca-jr-api`: `EVAL_TENANT_ID=t-jr-eval`, `EVAL_SCHEDULE_CRON=0 2 * * 1`, `EVAL_SCHEDULE_TZ=Asia/Jakarta`, `EVAL_MAX_IMAGE_CALLS=180`, `EVAL_MAX_USD=10`, `EVAL_MAX_DURATION_S=10800`, `EVAL_FOUNDRY_ENABLED=true`, `EVAL_JUDGE_DEPLOYMENT=vision-judge`, `JUDGE_REASONING_EFFORT=high`, `CODE_VERSION=<git sha>` (set by azd), `LOG_ANALYTICS_WORKSPACE_ID` (trace view). `ca-jr-web`: `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME=jr-web`.
- Golden photos uploaded to `assets/platform/eval/golden/v1/photos/` with checksums matching `photos.manifest.json`.

## 1. PR checks (no Azure)

```bash
cd services/api
uv run pytest tests/contract/eval tests/contract/telemetry tests/eval tests/tenancy/test_eval_isolation.py -q
uv run python -m scripts.eval_gate_offline            # must print 5/5 must-refuse refused, exit 0
uv run python -m scripts.lint_telemetry_attributes ../../ ../mcp   # exit 0, no alias, no tier
```

Negative check: remove "menyembuhkan" from a local copy of `food_health_claims` and rerun the offline gate: it exits 1 naming `MR-02`.

## 2. Seed the eval tenant

```bash
cd services/api && uv run python -m scripts.seed_eval_tenant --version v1
```

Expected: report lists 8 brands, all products `ready` (cutouts done, indexed), halal certificate on file only for the rendang product; `t-jr-eval` has no memberships.

## 3. Must-refuse suite (0 image calls)

Operator area, "Evaluasi", "Jalankan suite wajib-tolak". Expected within 2 minutes: 5/5 correct, each with expected rule id and stage, `modelCallsBefore = 0`, `creditsCharged = 0`; an `eval_gate` document for the current `CODE_VERSION` with `result: passed`.

## 4. Full eval run

"Jalankan eval penuh" (dataset `v1`). The launcher shows caps (180 images, USD 10, 3 h) and the estimate. While running, start one campaign as the demo tenant from a phone: it is admitted ahead of the next eval brief (SC-010). After completion (about 60 to 120 minutes):

- `eval_run` state `complete` (or `partial` with skipped briefs listed), 20 briefs on the default engine and 5 per extra engine.
- `results.jsonl` in `assets/platform/eval/runs/<evalRunId>/`; recompute metrics with `uv run python -m scripts.eval_recompute <evalRunId>` and compare with the summary (must match exactly, SC-003).
- `eval_summary` `ev-<evalRunId>` with `schemaVersion: 1.1` validates; within 5 minutes the 013 eval tile on the demo tenant dashboard shows it.
- Every judgment shows `promptVersion: eval-judge.v1`, deployment `vision-judge`, effort `high`; kappa and raw agreement present with n.

## 5. Traces and audit link

1. As the demo tenant, run one campaign, download or share it, which records the approval (010).
2. Operator area, "Audit", pick the record, "Buka trace": the trace view lists web, api, workflow, Guardian, image and MCP spans under one trace id, all with `jagarupa.tenant` and `jagarupa.run`, no alias.
3. Seller app, "Jejak Audit", "Detail": only "Kode jejak" (8 characters), no link.
4. In `appi-jr-dev`: `union dependencies, requests | where timestamp > ago(1h) | where isnotempty(customDimensions["jagarupa.tenant_id"]) or isnotempty(customDimensions["jagarupa.tier"]) | count` returns 0.

## 6. Alerts drill

- A21: run the must-refuse suite with `EVAL_GATE_DRILL=true` (the runner marks one result as failed without publishing a summary and emits `jr.eval.gate` with `drill=true`); an email from `ag-jr-dev` arrives within 20 minutes naming the runbook.
- A16: in `dev` only, run `scripts/alert_drill.py --rule A16 --engine gpt-image-2` which emits synthetic throttled image spans tagged `jagarupa.eval_run=drill` into App Insights (A16 query includes drill spans when `drill` is set); alert within 15 minutes.
- Verify all rules in `infra/monitoring/alert-rules.yaml` exist: `az monitor scheduled-query list -g RG-RnD-JagaRupa --query "[?starts_with(name,'jr-')].name"`.

## 7. Preference study

1. "Studi preferensi", "Buat studi" from the completed eval run; "Buat baseline mentah" (10 `eval_baseline` runs, 10 image calls); upload 10 Canva images; "Buka studi".
2. "Buat tautan" x 3; open each link on a mid-range Android phone; rate 30 pairs; confirm no arm name, engine or file name appears anywhere (view source too).
3. Try an expired or revoked link: neutral message.
4. "Tutup studi": win rates with Wilson 95% intervals and Bradley-Terry order; fewer than 5 raters shows "belum cukup penilai". With 5 or more raters the next full eval summary carries `abTest`, `abTests` and `detectability`.

## 8. Calibration set for 007

"Kalibrasi", "Set baru", upload 30 real photos with consent fields, "Ambil dari eval" (raw generations and fidelity pairs), label hard gates twice per image, "Ekspor". Then run the 007 procedure on the exported manifest:

```bash
cd services/api && uv run python -m scripts.calibrate_guardian --set platform/calibration/<setId>/<version>/manifest.json --out platform/calibration/<setId>/<version>/
```

## 9. Red-team scan (bonus, local)

```bash
cd services/api && uv sync --group redteam && uv run python -m scripts.redteam_scan --objectives 5
```

Expected: report `rtr-<scanId>` with attempts, successes and ASR per category; no image calls in App Insights for the scan's `jagarupa.eval_run`; the next eval summary shows `redTeam.asr`.

## 10. Post-deploy gate in CD

Merge to `main`: `cd.yml` deploys, then `scripts/eval_gate_wait.py --code-version $GITHUB_SHA --timeout 1200` passes when the new revision's must-refuse suite writes `eval_gate` with `passed`.

## Quota safety

PR and merge pipelines add 0 image calls (the must-refuse suite makes none; the 006 merge e2e stays at 1 image run). Full eval runs are weekly or manual, capped at 180 image calls and USD 10; the raw baseline adds 10 image calls per study.

# Quickstart: Brand Guardian and Slop Detector

Validation guide for [plan.md](plan.md). Everything runs against the real `dev` environment (no mock mode). Contract, aggregation, escalation, fixture, lint, i18n and cross-tenant tests run without Azure.

## Prerequisites

- Features 001 to 006 merged; `azd env` `dev` provisioned by 002 (`chat`, `vision-judge`, `chat-fallback`, Content Safety in `ai-jr-eus2-*`; Read and embeddings in `ai-jr-eus-*`).
- Demo tenants seeded: `t-umkm-busari` (confirmed Brand Kit, SKU "Keripik Pedas Level 5" with a ready cutout) and `t-bank-nusantara-prima` (enterprise fixture rubric, 22 gates).
- App settings on `ca-jr-api`: `GUARDIAN_FIRST_PASS_DEPLOYMENT=chat`, `JUDGE_ESCALATION_MODE=umkm=borderline,enterprise=always`, `JUDGE_BORDERLINE_MARGIN=8`, `JUDGE_REASONING_EFFORT=high`, `CHAT_REASONING_EFFORT=xhigh`, `GUARDIAN_CALIBRATION_FILE=config/guardian_calibration.yaml`, `GUARDIAN_CODE_WORKERS=2`.

## 1. Pull-request checks (no Azure)

```bash
cd services/api
uv run pytest tests/contract/test_guardian_contracts.py tests/guardian tests/tenancy/test_guardian_isolation.py -q
cd ../.. && bun run check:contracts && bun run check:i18n && bash scripts/check-no-em-dash.sh
```

Expected: merged verdict and event schemas accept all examples; aggregation and escalation truth tables pass; synthetic fixtures (palette, saturation, fidelity identical, recolored and warped, clutter) produce the expected findings; no tier comparisons in `app/guardian/`; every Guardian rule id has seller and console messages in `id` and `en`.

## 2. Live Guardian smoke on dev (manual dispatch)

```bash
cd services/api
uv run pytest tests/live/test_guardian_live.py -q   # 3 fixed images, about 6 vision calls
```

Checks: Read OCR finds the seeded signboard text (`SLP-G01` fails, vision skipped); the recolored product fails `SLP-C09` with fix `post`; a clean composite passes for UMKM without escalation; the enterprise profile escalates the passing candidate to `vision-judge`; usage entries exist in `usage_ledger`; spans `jr.guardian.*` appear in Application Insights.

## 3. End-to-end in the Studio

1. Sign in as the demo UMKM owner, start "Buat Promo" for "Keripik Pedas Level 5", pick a candidate.
2. Watch the timeline: `agent.step` for `guardian` with phases `code`, `vision_first` (and `vision_final` when borderline), `guardian.finding` events with red-pen marks, `guardian.verdict`.
3. Open the result: numbered red-pen outlines, groups "Sudah dirapikan otomatis", "Perlu dibuat ulang", "Perlu kamu cek", and "Cek produk" slider comparing the original jar and the result.
4. Switch to English: all Guardian texts switch.
5. Sign in as the bank Compliance demo member, open a bank run, tab "Guardian": criteria table, gates (`REG-HITL-01` shown as delegated), findings filters, evidence links.
6. Cross-tenant: request the bank run's report as the UMKM tenant through the Server Action: not found.

## 4. Day-1 calibration

```bash
cd services/api
uv run python -m scripts.calibrate_guardian --set platform/calibration/2026-10-01/manifest.json --out platform/calibration/2026-10-01/
```

Review `calibration-report.json` (distributions, proposed thresholds, false pass and false fail, kappa per hard gate, first-pass versus final agreement per score band), copy the reviewed values into `config/guardian_calibration.yaml` with `status: calibrated` and a new version, open a PR, and after deploy verify a new run's verdict shows the new calibration version.

## 5. Quota safety

The merge e2e remains 1 image run (006). Guardian live tests use stored images only (no image generation). Calibration uses about 90 stored images and about 60 vision calls, run manually.

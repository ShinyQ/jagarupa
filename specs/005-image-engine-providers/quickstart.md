# Quickstart: Image Engine Providers

Validation guide. Development runs against the real `dev` environment (no mock mode). Contracts: [contracts/README.md](contracts/README.md); entities: [data-model.md](data-model.md).

## Prerequisites

- Features 001 to 004 merged; `dev` provisioned by 002 with at least `image-gpt2` and one more engine (`JR_DEPLOY_IMAGE_FLUX=true` recommended to exercise the Content Safety path; `JR_DEPLOY_IMAGE_MAI=true` plus `IMAGE_ALLOW_PREVIEW_MODELS=true` to exercise preview gating).
- `az login` as a developer with the dev data-plane roles (002 role matrix); `azd env get-values` exported for local api runs (`IMAGE_*`, `AZURE_CONTENT_SAFETY_ENDPOINT`, Cosmos and Blob endpoints).
- Budget: each probe is one draft-quality image; keep a validation session under 10 image operations.

## 1. Contract and unit checks (no Azure, same as PR CI)

```bash
cd services/api
uv run pytest tests/contract -k "images or engines or events or openapi" -q
uv run pytest tests/images -q          # sizing table, pricing golden, quality policy, limiter, safety enforcement
uv run pytest tests/tenancy -k images -q   # cross-tenant: generations, links, usage, estimates, probe
cd ../.. && bun run check:i18n && scripts/check-no-em-dash.sh
```

Expected: every adapter's capabilities validate against `image-capabilities.v1`; sizing gives 1088x1088, 1088x1360, 1088x1920, 1216x640, 1504x1504 for `gpt-image-2` targets from doc 09; the `gpt-image-2` default plan estimate is within 10% of USD 0.094 (IDR about 1,690); no stage resolves to `high`; the limiter never starts more than `rpm` operations in a rolling 60 s window; any engine with filter `no` or `unverified` yields no image without a safety decision.

## 2. Catalog and estimate (US1, US5)

1. `bun run dev` (web) and `uv run uvicorn main:app --port 8000` (api) with dev settings; sign in with demo login (`t-umkm-busari`).
2. Open Pengaturan > Mesin gambar: Standar (default), Cepat, Gaya alternatif are listed with badges and Rupiah estimates; Eksperimental is absent.
3. With previews enabled and `mai-image-2.6-flash` added to the dev allowlist, Eksperimental is listed.
4. As demo, try to change the default: refused (`DEMO_READ_ONLY`). With a non-demo owner in a dev test tenant: allow Gaya alternatif, set it default, toggle "Ganti mesin otomatis"; confirm audit entries.

## 3. Engine probe per engine (US2)

1. On the settings page tap "Coba mesin" for Standar, scene `meja-kayu-pagi`, ratio 9:16.
2. The run timeline shows `run.accepted` with estimated credits, partial frames (Standar streams), then `image.generated` with the 1080x1920 working image.
3. `GET /api/v1/runs/{runId}/generations` (through the Server Action) shows requested 1088x1920, delivered 1088x1920, fit `crop`, `safetyAction: not_required`, `c2paManifestPresent: true`.
4. Repeat with Gaya alternatif (FLUX): no partial frames, synthetic progress every 3 s, `safetyAction: pass` with Content Safety source recorded before the image appears.
5. In Cosmos `usage_ledger`, an `image_usage` entry per generation with units and USD; the run's settle entry equals the probe credits.

## 4. Pacing and fairness (US3)

```bash
cd services/api
uv run python -m scripts.engine_burst --engine gpt-image-2 --ops 7 --tenants t-umkm-busari,t-umkm-devtest
```

Expected (dev, quota cost 7 draft images): at most 5 starts in any 60 s window, at most 2 in flight, `status.waiting_quota` events with `resource: gpt-image-2` and positions, both tenants progress (equal weights); a 429 (if hit) is retried after `retry-after`.

## 5. Fallback (US4)

1. Set `IMAGE_RATE_LIMITS_RPM` for `gpt-image-2` to `0` on a local api run (no redeploy) and start a probe with fallback on: `image.engine_switched` from `gpt-image-2` to the next allowed engine with reason `capacity_zero`, run `image.fallbackFrom` recorded.
2. Repeat with the probe's `allowFallback: false`: waiting status, then `run.failed` with `IMAGE_QUOTA_EXHAUSTED` after 180 s and a refund entry.

## 6. Parity (US6)

```bash
cd services/api
uv run python -m scripts.engine_parity --engines gpt-image-2,flux-2-pro --budget 12 --out ../../parity-report.local.json
```

Expected: report validates against `engine-parity-report.v1`; after an operator copies the summary into `config/image_parity.yaml` and restarts the api, measured engines drop the "perkiraan" label and use measured prices. Delete the local report file after review.

## 7. Live per-engine smoke (manual dispatch)

Run the `engines-live` workflow: one probe per enabled engine on a dev test tenant whose allowed list covers the dev allowlist (`IMAGE_MODELS_ALLOWED_UMKM=*` on dev); the job asserts generation records, usage entries, Content Safety decisions for FLUX/MAI and SSE events.

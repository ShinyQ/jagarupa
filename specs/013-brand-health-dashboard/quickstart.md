# Quickstart: 013 Brand Health Dashboard

Real Azure `dev` only (no mock mode). Prerequisites: features 001 to 011 deployed to `dev` (single UMKM product, no tiers); `azd env` for `dev` selected; you are signed in with `az login`.

## 1. Configure

1. Add your JagaRupa user id (`u-...`, derived from your Entra issuer and subject) to `PLATFORM_OPS_ALLOWLIST` for `ca-jr-web` and `ca-jr-api` (azd env value, applied by `azd deploy`); `OPS_WORKBOOK_URL` is written by the postprovision step after the workbook deploys.
2. Review `services/api/config/health_metrics.yaml`, `value_model.yaml`, `ops_budget.yaml`; `uv run python -m scripts.validate_health_config` validates them against `contracts/health/health-config.v1.schema.json`.

## 2. PR checks (no Azure)

```bash
cd services/api
uv run pytest tests/contract -k "health or eval_summary or audit_patch or workbook" -q
uv run pytest tests/health tests/tenancy -k "health or ops" -q
cd ../.. && bun run typecheck && bun run lint && node scripts/check-i18n.mjs
```

Expect: OpenAPI snapshot includes the 11 health paths; examples validate; reducers match the recorded fixtures; cross-tenant suite green (every query carries the session tenant prefix, foreign brand ids return `BRAND_NOT_FOUND`, cache isolation holds); operator refusal tests green for non-allowlisted, demo and tenant owner sessions.

## 3. Live check on `dev`

1. Sign in with demo login (`t-umkm-busari`) on a phone profile: the home health card shows credits, assets made, "X dari Y aset lolos" and "Hemat sekitar Rp ..." with the "perkiraan" method; "Lihat detail" opens `/app/health`.
2. On `/app/health` (phone and 1280 px desktop web) expect summary cards with n, trend charts, rules table, cost and engines for the last 30 days, the "updated at" stamp, and the eval tile ("Belum ada hasil eval" until 016 publishes).
3. Apply a brand, a channel and an engine; confirm the address bar keeps the filters.
4. Open a rule, follow the run, asset and audit links.
5. On desktop web export Excel and PDF; compare values with the screen; confirm an audit entry `health.exported`.
6. Publish the example eval summary for a smoke check: `uv run python -m scripts.publish_eval_summary --file contracts/health/examples/eval-summary.example.json --dry-run` (then without `--dry-run` only in `dev`); reload the dashboard within 5 minutes: the tile shows values and target markers. Delete the example doc afterwards with `--delete ev-2026-10-02-v1-a1b2c3`.
7. Sign in with your Entra ID account on the ops allowlist and open `/ops/health`: platform metrics, tenant table, engine quota, budget card against `budget-jr-dev` USD 150, eval tile with report link, workbook link. Sign in as a demo session and confirm `/ops/health` shows "tidak punya akses".
8. `uv run python -m scripts.health_live_check` compares dashboard values with direct Cosmos queries for `t-umkm-busari` and a second test seller tenant and prints mismatches (expect none). No image runs are started.

## 4. Workbook

`azd provision` (or the 002 monitoring module) deploys `wb-jr-dev`; open it from the operator view and switch `Tenant` and `Engine`.

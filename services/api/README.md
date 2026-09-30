# JagaRupa api (FastAPI)

Internal service behind the Next.js BFF (browsers never call it). Feature 001 provides tenancy,
the run lifecycle with resumable SSE, credits, the fair queue and the G1 input gate hook.

```bash
uv sync
uv run uvicorn main:app --reload --port 8000     # needs services/api/.env (see .env.example)
uv run ruff check app
uv run pytest -q                                  # contract, tenancy, runs, credits, queue (no Azure)
uv run python -m scripts.export_openapi           # regenerate contracts/openapi/api.snapshot.json
uv run python -m scripts.seed_demo_tenants        # idempotent demo tenant t-umkm-busari
uv run python -m scripts.sync_cosmos --dry-run    # expected Cosmos layout
JR_LIVE_TESTS=1 uv run pytest -q -m live          # same guarantees against dev Cosmos (after 002)
```

Layout (vertical slices):

| Path | Purpose |
|---|---|
| `app/core/` | settings with model guardrails, error envelope, caller token verification, telemetry |
| `app/tenancy/` | `TenantContext` dependency, repositories, allowlist provisioning, settings, audit, blob paths, engine catalog |
| `app/runs/` | run models, event store, SSE, service, registry, restart recovery, run kinds (`self_test`) |
| `app/credits/` | ledger (reserve, settle, refund) and plan/price config |
| `app/queue/` | weighted fair queue |
| `app/guardrails/` | G1 input gate hook (fail closed) |
| `config/` | `platform.yaml` (plans, prices), `image_engines.yaml` (catalog) |
| `tests/` | contract and cross-tenant suites with in-process repository doubles (tests only) |

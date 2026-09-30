# Quickstart: Platform Foundation validation

How to prove 001 works. No mock mode: runtime scenarios use the real Azure `dev` environment (provisioned by feature 002, RG `RG-RnD-JagaRupa`). CI scenarios need no Azure.

## Prerequisites

- `bun` 1.3.9, `uv`, Python 3.11+, Azure CLI signed in (`az login`) to subscription `IUR-AI-ML-9K` with data roles on `cosmos-jr-dev` and `stjr*` (granted by 002), and your `oid` listed in the api setting `API_TRUSTED_CALLER_OIDS`.
- `.env.local` (web) and `services/api/.env` filled from `azd env get-values` (names in `docs/deployment/00-conventions.md`), including `AUTH_SESSION_SECRET`, `DEMO_LOGIN_ENABLED=true`, `SELLER_ALLOWLIST` and Entra ID settings.
- Seed the demo tenant `t-umkm-busari` once (idempotent): `cd services/api && uv run python -m scripts.seed_demo_tenants`.

## A. CI checks (no Azure)

```bash
bun install && bun run typecheck && bun run lint && bun run build
node scripts/check-i18n.mjs            # key parity id/en, no em dashes in messages
node scripts/lint-mcp-schemas.mjs      # passes; negative fixture test proves it fails on anyOf
bash scripts/check-no-em-dash.sh
cd services/api && uv sync && uv run ruff check app && uv run pytest -q tests/contract tests/tenancy tests/runs tests/credits tests/queue
```

Expected: all green. Changing a response model without `uv run python -m scripts.export_openapi` makes `test_openapi_snapshot` fail with a diff (SC-007, US8).

## B. Demo login (US1, SC-001)

1. `cd services/api && uv run uvicorn main:app --port 8000` and `bun run dev`.
2. Open `http://localhost:3000/login` on a phone-sized viewport, choose "Masuk sebagai demo".
3. Expected: seller home `/app` for "Bu Sari" (`t-umkm-busari`) in Bahasa, bottom nav, credit balance shown.
4. Widen the viewport to desktop. Expected: same seller surface with side navigation (Beranda, Proses, Akun), only `t-umkm-busari` data.
5. Open Akun, then settings, and try to save a change as demo. Expected: refused with the localized `DEMO_READ_ONLY` message.
6. Set `DEMO_LOGIN_ENABLED=false`, restart web. Expected: demo button hidden, `POST /api/v1/auth/demo` returns 403, existing demo cookie redirects to `/login`.

## C. Run lifecycle across the 200 s cap (US3, SC-003, SC-004)

1. As demo on `t-umkm-busari`, start a self-test run with `durationSeconds=600`, `intervalSeconds=5` from the seller home.
2. Expected: accepted within 2 s, timeline shows `run.accepted`, `run.started`, ticks.
3. Watch the network panel: the events stream closes at about 200 s and reconnects with `Last-Event-ID`; toggle offline for 20 s once.
4. Expected at the end: `run.succeeded`; seq numbers 1..N with no gap or duplicate (the timeline shows a counter); balance reduced by 1 credit; ledger shows one `reserve` and one `settle`.
5. Reload the run page after completion. Expected: full history replayed, stream closes after the terminal event.

## D. Tenant isolation (US2, SC-002)

- Automated: `uv run pytest -q tests/tenancy` (injects tenant ids in bodies, queries and headers; cross-tenant run status, events, cancel, settings).
- Manual spot check: copy a run id from `t-umkm-busari`, sign in as an allowlisted seller (section E) and open `/app/runs/<id>`. Expected: not found.
- Live variant after 002: `uv run pytest -q -m live tests/tenancy` against `dev` Cosmos.

## E. Seller sign-in and PWA (US4, SC-005, SC-012)

1. Add your Microsoft account email to `SELLER_ALLOWLIST`. On an Android phone (Chrome, 4G throttling), choose "Masuk dengan Microsoft" and complete Entra ID sign-in.
2. Expected: a new UMKM tenant, owner role, free-plan grant visible on the home within 60 s.
3. Sign in with a non-allowlisted Microsoft account. Expected: "Belum ada akses" page, no tenant created.
4. Install to home screen; reopen from the icon (standalone). Turn on airplane mode and navigate. Expected: Bahasa offline page.
5. Toggle English. Expected: all copy switches; preference kept after reload.

## F. Tenant settings (US6)

1. Sign in as the owner of your provisioned tenant (section E).
2. Settings: set default engine to an engine not in the allowed list. Expected: `ENGINE_NOT_ALLOWED`. Set a valid one. Expected: saved and audited.

## G. Credits and fair queue (US7, SC-008, SC-009)

- Automated: `uv run pytest -q tests/credits tests/queue` (20 concurrent reservations never go negative; weighted fairness bound; refund on block, cancel and restart).
- Manual: start two self-test runs quickly on `t-umkm-busari`. Expected: the second shows "Menunggu giliran" (`status.waiting_quota`).

## H. Template removal (US9, SC-010)

Open `/chat`, `/playground`, `/agents`, `/example`, `/analytics`, `/models`, `/users`, `/logs`. Expected: not found. `contracts/openapi/api.snapshot.json` contains none of those operations.

# Quickstart: Campaign Planner (validation guide)

Validates the feature end to end on the real `dev` environment (no mock mode) plus the PR checks that run without Azure. Contracts: [contracts/](contracts); data shapes: [data-model.md](data-model.md).

## Prerequisites

- Features 001 to 011 and 013 deployed to `dev` (`azd up` in `RG-RnD-JagaRupa`), `t-umkm-busari` seeded with a confirmed Brand Kit (style preset `hangat_dapur`), at least 2 library products with ready cutouts, and credits.
- `services/api/config/moment_calendar.yaml` filled for 2026 and 2027 (configured dates from official sources, `verified` set honestly) and `planner.yaml` defaults.
- Local: `bun install`, `cd services/api && uv sync`.

## PR checks (no Azure)

```bash
cd services/api
uv run python -m scripts.validate_moment_calendar config/moment_calendar.yaml
uv run pytest tests/contract -k "planner or brief_patch or notification_patch or audit_patch" -q
uv run pytest tests/planner tests/tenancy -k planner -q
cd ../.. && bun run typecheck && bun run lint && node scripts/check-i18n.mjs && node scripts/lint-mcp-schemas.mjs && ./scripts/check-no-em-dash.sh
```

Expected: calendar valid; OpenAPI snapshot shows 20 planner operations and no other diff; merged CampaignBrief, notification and audit schemas validate all 006 to 014 examples; no new run event type; resolver, dispatcher (fake clock), series check and cross-tenant suites green; i18n parity; no em dashes.

## Scenario 1: calendar (US1)

1. Sign in with demo login (`t-umkm-busari`) on a 360 px wide mobile browser, open `/app/planner`.
2. Expect the current month agenda with Gajian and any twin date; tap "3 bulan": the quarter shows 11.11, 12.12, Natal, Tahun Baru; unverified configured dates show "perkiraan"; configured moments without a year entry show "Tanggal belum ditetapkan" and are not selectable.
3. Toggle English: names and hints switch; dates use the English format.

## Scenario 2: create, estimate, confirm without generating (US2, quota-safe)

1. From the calendar select 11.11 and 12.12, "Buat rencana", pick 1 product (demo cap 3 items), keep channels and the series look, open the review.
2. Expect 2 items with briefs (occasion, product, channels, preset `hangat_dapur`, candidate count 1), per-item and total estimate in Rupiah and credits, "Kredit cukup untuk X dari 2 item".
3. Add the claim "menyembuhkan masuk angin" to one item: expect a BLOCKER finding with rule id and fix hint and a disabled confirm; remove the claim; confirm.
4. Expect plan state `active`, items `scheduled` with start windows, no new run and no ledger reservation (check `usage_ledger` for the tenant), an audit entry `plan.confirmed`.

## Scenario 3: one item generated through the fair queue (US3, US4, US5; manual dispatch only, 1 image run)

1. On the active plan tap "Buat sekarang" on one item.
2. Within one dispatcher cycle (60 s) expect exactly one campaign run with `campaign.plan` linkage and a reservation for that item only; the plan shows the live timeline (agent steps, image partials, Guardian verdict) through the existing run events; no pick step (N = 1).
3. When it ends expect the item `ready`, a "Promo siap dicek" notification, the 010 result screen with plan navigation; download or share the item (which records the approval, 010) and expect the item `approved`.
4. Series check shows "not enough items" until a second item has a result.

Live test equivalent: `cd services/api && uv run pytest tests/live/test_planner_live.py -q` (manual workflow dispatch only).

## Scenario 4: cancel with refunds (US6)

1. Create a 2-item plan, "Buat sekarang" on item 1, and cancel the plan while item 1 is queued or running.
2. Expect item 1's run to end `run.cancelled` with the 001 settle and refund entries, item 2 `cancelled` with no ledger entry, the plan read-only with "Rp X dikembalikan" equal to the ledger refund, and audit entries `plan.cancelled` and `plan.item_cancelled`.

## Scenario 5: reminders and custom moments (US5, US7; non-demo tester tenant)

1. As an allowlisted tester owner, set time zone `Asia/Makassar`, province Bali; expect regional moments to appear.
2. Add custom moment "Pameran Kriya Ubud" for a 4-day range; expect it in the calendar only for this tenant; try a name with a banned term and expect `CUSTOM_MOMENT_BLOCKED`.
3. Force the reminder job with `uv run python -m scripts.run_planner_reminders --tenant-self --now 2026-11-28T09:00+08:00` (operator script, dev only): expect one `moment_upcoming` for 12.12 when no plan covers it and no duplicate on a second run.

## Scenario 6: cross-tenant (automated)

`uv run pytest tests/tenancy/test_planner_cross_tenant.py -q`: tenant A cannot read, list, patch, estimate, precheck, confirm, cancel, start, retry, series-check tenant B plans or items, cannot use or see B's custom moments, receives no B reminders, and the dispatcher admits B's items only with B's context.

## e2e (merge to `main` and manual)

`bun run test:e2e -- planner.spec.ts` against `dev`: demo login, open calendar, create a 1-item plan for a moment at least 2 months away, estimate, confirm (scheduled), cancel. 0 image runs.

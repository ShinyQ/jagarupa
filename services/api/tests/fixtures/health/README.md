# Health fixtures (feature 013, T021)

Recorded record shapes for two seller tenants, used as parser inputs for the reducer tests and as
the data of the recording Cosmos double (`tests/health/doubles.py`). Not a runtime mode.

`records.json` holds documents per container (`runs`, `usage_ledger`, `audit`, `brands`,
`tenants`). "Today" is pinned to 2026-09-30 (`tests/health/env.py`); the default query period is
2026-09-01 to 2026-09-30 and the previous period 2026-08-02 to 2026-08-31.

## Tenant A `t-umkm-alpha` (brand `b-MU7E2PXEH2FBJTOQ2FH6L4XFTN` "Kopi Alpha", plan free)

| Run | Created | State | Notes |
|---|---|---|---|
| `r-A1` | 09-10 | succeeded | loop 0 pass, final `ca-A1` pass (SLP-C07 fixed in post), seller confirmed HAL-02, asset approved flag, usage 0.08 image + 0.02 text |
| `r-A2` | 09-12 | succeeded | engine switch flux-2-pro to gpt-image-2, first candidate `refine` (PROD-01), loops 1, finals `ca-A2` fail (PROD-01 open, generated) and `ca-A3` pass (cutout, not generated), campaign result approved, usage 0.03 flux + 0.12 gpt, throttled flux generation, one discarded gpt generation |
| `r-A3` | 09-15 | succeeded | loop 0 pass, final `ca-A4` pass, no usage entry (incomplete ledger run), not approved |
| `r-A4` | 09-16 | cancelled | volume only |
| `r-A5` | 09-17 | failed `SYSTEM_RESTART` | platform failure, volume only |
| `r-A6` | 09-18 | succeeded | `self_test`, ignored |
| `r-AP1` | 08-20 | succeeded | previous period: pass, PROD-01 resolved, usage 0.05 |

Audit: one `g1.blocked`, one `rules.precheck_refused` (HAL-01), one `image.safety_discarded`
(same generation as `g-A2c`, deduplicated), asset audit record `aar-A1` for `ca-A1`.
Credits: balance available 9, reserved 0; grant 20, settle 5 and 6, refund 2.

### Expected values (current period, no filter)

| Value | Expected |
|---|---|
| campaign runs (`runs`) | 5 (previous 1) |
| first pass | 2 of 3 = 0.6667 |
| final | 2 of 3 = 0.6667 (`finalCompliance` 2 of 3) |
| average loops | 0.3333 (n 3) |
| rubric, slop means | 81.5, 74.75 (n 4) |
| slop bands | below60 0, band60to74 1, pass75 3 |
| fidelity | 2 of 3 = 0.6667, excludedNonGenerated 1 |
| refusals | count 2 (inputGate 1, precheck 1), n 7, rate 0.2857, top rule HAL-01 |
| safety | total 2 (image_content_safety 1 severity "4", input_gate 1 severity "BLOCKER") |
| cost | runs 5, averaged runs 2 (`r-A1` 0.10, `r-A2` 0.15), perRunUsd 0.125, perRunIdr 2238, totalUsd 0.25, totalIdr 4475, incompleteRuns 1, fx 17900 |
| cost per asset | 3 assets made, 0.083333 USD, 1492 IDR |
| estimate | compared 2, excluded 1, meanDiffPct 25.0, overrunShare 0.5 |
| credits | available 9, reserved 0, consumed 11, refunded 2, granted 20 |
| latency | p50 90000, p95 120000, queue p50 5000 (n 3) |
| value | assetsMade 3, idr 105000 - 4475 = 100525 |
| engines | gpt-image-2: runs 3, images 3, render p50 25000 p95 30000, cost per image 0.066667 USD, safety discards 1; flux-2-pro: runs 0, fallbacks 1, throttled 1 |
| rules | HAL-02 (confirmed), PROD-01 (1, previous 1, delta 0), SLP-C07 (fixed in post share 1.0) |

## Tenant B `t-umkm-bravo` (brand `b-IHHS5EUQQ3QE57G3FS5IIZ4WWX` "Batik Bravo", plan demo)

One run `r-B1` (09-14, flux-2-pro, loops 2, final `ca-B1` fail with BRV-01 BLOCKER and a Guardian
safety finding SAF-01 on channel `tiktokshop_main`), usage 0.5 USD, balance available 3 and
reserved 5. None of these ids, rules or channels may appear in tenant A responses.

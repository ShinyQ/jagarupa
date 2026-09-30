# Quickstart: Campaign Engine and Studio validation

Validation guide for [spec.md](spec.md). Contracts: [contracts/](contracts). Data: [data-model.md](data-model.md). No mock mode: live steps run against the `dev` environment; PR checks run without Azure.

## Prerequisites

- Features 001 to 005 merged; `dev` provisioned by 002 (`chat`, `chat-fallback`, `vision-judge`, `image-gpt2`, Content Safety with `jr-id-terms` and `jr-brand-banned`, Cosmos `runs`, `events`, `brands`, `usage_ledger`, `audit`, Blob `cutouts`, `raw-generations`, `assets`).
- Demo tenant seeded: `t-umkm-busari` with a confirmed Brand Kit v1 and at least one SKU with a ready cutout (003 seed + 004 seed); a second allowlisted dev test tenant (Entra sign-in, auto-created owner tenant) for the cross-tenant spot check.
- Local: `bun install`, `cd services/api && uv sync`; `az login` for live steps (`DefaultAzureCredential`).

## 1. PR checks (no Azure)

```bash
cd services/api
uv run pytest tests/contract -k "campaign or event or openapi" -q     # schemas, examples, merged envelope, snapshot, flat lint
uv run pytest tests/campaign -q                                       # edge truth table, progress-per-node, shot spec validator,
                                                                      # composite pixels, copy checks, N reduction, no tenant-type branch lint
uv run pytest tests/tenancy -k campaign -q                            # cross-tenant suite
cd ../.. && bun run typecheck && bun run lint && node scripts/check-i18n.mjs && scripts/check-no-em-dash.sh
```

Expected: all green; merged event schema accepts every example in `contracts/events/examples/` and rejects wrong payloads.

## 2. Admission and G1 (live, `dev`)

1. Sign in with demo login as the UMKM tenant, open Studio (`/app/studio`).
2. Enter claim "menyembuhkan diabetes" and tap "Mulai": refused before any model call with the rule id and fix hint; no run in the runs list; credits unchanged.
3. Enter a prompt-attack string in "Pesan utama": refused `INPUT_BLOCKED` (G1) with a Bahasa reason.
4. Choose a product without a valid halal certificate: "Tampilkan logo halal" disabled with an explanation.

## 3. UMKM happy path (live, quota-aware)

1. Fill the brief as in `contracts/examples/campaign-brief.umkm.json`; confirm the estimate shows IDR, max credits, N and loop cap.
2. Start. Expect `202` within 2 s, timeline: queued, running, agent steps, references (no logo), drafts streaming, contact sheet with N candidates.
3. Tag one candidate "terlalu AI", pick another with "ini bagus". Expect `pick.received`, refine at `medium`, Guardian verdict (default hook: `not_evaluated` until 007), copy ready in Bahasa, `run.succeeded` with `campaign-result.v1` result.
4. Open the credits view: one reservation and one settlement; actual IDR shown next to the estimate.
5. Inspect the run detail: every candidate has a composite record; references list no `logo` asset; shot specs validate.

Quota note: one campaign run uses at most N drafts + 1 final + loop-cap refines image operations (default 4 + 1 + 2); run at most one live campaign per check window on `dev`.

## 4. Reconnect, reload, cancel

1. During a run, toggle the browser offline twice and reload once; the timeline shows every event once, in order.
2. Start another run and cancel during the draft stage: `run.cancelled` within 5 s of the request, no further image calls in traces, credits reconciled.

## 5. Desktop layout and English copy

Open the same run on a desktop browser (`/app/studio/runs/{id}`): two-pane timeline with rule ids and evidence per finding; loop cap 2 shown; the render plan never contains `high`. Request English in a new brief: EN copy derived from ID.

## 6. Replay

As the owner, pin the finished run ("Simpan sebagai putar ulang"). From a demo session start "Putar ulang": full timeline in at most 90 s, "Putar ulang" label on every screen, 0 credits, no model spans in Application Insights for that run.

## 7. Cross-tenant spot check (live)

From the second dev test tenant, request the demo tenant run's detail, candidate link, pick and pin via the Server Actions with the UMKM run id: all return not found.

## 8. Operator golden set

```bash
cd services/api && uv run python -m scripts.golden_campaigns --tenant t-umkm-busari --out ../../.agent/reports/golden-006.json
```

Expected: must-refuse briefs 100% refused; report lists outcome, loops, cost and copy check results per brief.

# Quickstart: Auto Brand Kit (validation guide)

Runs against the real Azure `dev` environment (no mock mode). Prerequisites: 001 to 003 deployed (`azd up` done, post-provision seeding finished incl. `60_seed_library.py` and `61_seed_brand.py`), a phone-sized browser (Chrome device mode 412x915) and a desktop browser. Contracts: [contracts/](contracts/README.md). Data: [data-model.md](data-model.md).

## A. Contract checks (every PR, no Azure)

```bash
cd services/api && uv run pytest tests/contract -q        # openapi snapshot, event schema + brandkit example, brand schemas, flat lint, rubric weights
cd services/api && uv run pytest tests/brand -q -m "not live"  # CIEDE2000 and WCAG golden values, rubric instantiation, cross-tenant api suite (fixtures)
bun run typecheck && bun run lint && node scripts/check-i18n.mjs   # brand.* and errors.BRANDKIT_* parity
```

Expected: all green; the enterprise rubric fixture validates against `rubric.v1` unchanged.

## B. Seeded demo kit (US2, US3)

1. Sign in with demo login as `t-umkm-busari` on the phone viewport; open "Merek".
2. Expect version 1 active: logo variants, 5 named colors with contrast badges, font pairing, "Santai, kak", 4 presets with previews on Bu Sari's own photo, 5 do and 5 don't, "Aturan" summary (lulus 75, maksimal 2 putaran).
3. Tap "Ubah", swap accent to another candidate, choose pairing 2, set sapaan "kamu", tap "Pakai Brand Kit ini". Expect version 2 active and a downloadable `brandbook.id.md`.
4. `GET /api/v1/brand/resolved` (console debug page or api test client with a demo token) validates against `contracts/resolved-brand.v1.schema.json`; `rubric.refine.max_loops == 2`, `scoring.pass_threshold == 75`.

## C. Live kit run (US1, SC-002)

1. With the demo UMKM tenant, open "Merek" > "Buat ulang"; keep pre-selection (logo + up to 10 products) and answers; start.
2. Expect progress steps `brandkit.*` in Bahasa and sections filling in; kill the network for 20 s mid-run and restore: missed steps replay, no duplicates.
3. Draft complete in under 2 minutes; changed sections are marked vs version 2; discard the draft (active version unchanged).

## D. Rollback and pinning (US5)

1. History shows versions 1 and 2; roll back to 1. Expect version 3 active with version 1 content, audit entry `brand.kit_rolled_back`.
2. `GET /api/v1/brand/resolved?version=2` still returns version 2.

## E. Regulated profile (US4, SC-010)

1. Sign in as a non-demo pilot UMKM owner (demo refuses regulated writes: expect `DEMO_READ_ONLY` if tried in demo).
2. Add a halal certificate (expiry next year) covering product A, PIRT `213320101234526` on product A, tick attestation, save.
3. Try PIRT `12345`, BPOM `MX 123`, expiry yesterday: each refused with a Bahasa format message.
4. Resolve: product A `halal.status == valid`, product B `none`, `regulated.verified == false`; kit version unchanged, regulated revision incremented.

## F. Cross-tenant (every PR with fixtures, live on main)

```bash
cd services/api && uv run pytest tests/brand -q -m live      # needs dev env and two pilot test tenants
```

Expected: tenant A gets `NOT_FOUND` for every brand, draft, version, brand book link, resolve and regulated operation of tenant B, and `BRANDKIT_INPUT_INELIGIBLE` when starting a kit with tenant B asset ids.

## G. E2E happy path (main and manual dispatch)

`bunx playwright test e2e/brand.spec.ts --project=dev`: demo UMKM opens the kit card, swaps one color, confirms, sees the new version. No kit run and no image engine call.

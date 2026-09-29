# Quickstart: Smart Asset Library (validation guide)

Validates 003 against the real `dev` environment (no mock mode). Prerequisites: 001 and 002 merged and deployed (`azd up` done, post-provision green), `az login` as an Operator, `bun install`, `cd services/api && uv sync`.

## 1. Contracts without Azure (every PR)

```bash
bun run typecheck && bun run lint
node scripts/lint-mcp-schemas.mjs            # flat lint now also covers contracts/library/*.json
node scripts/check-i18n.mjs                  # library.category.*, library.tip.*, errors.LIBRARY_* parity
cd services/api && uv run pytest tests/contract tests/library -m "not live" -q
```

Expected: OpenAPI snapshot includes `/api/v1/library/*`; `library.asset_processed` examples validate; index field contract passes; query builder test proves every query carries `tenantId eq '<tenant>' and kind eq 'library'`; cross-tenant suite (doubles) passes.

## 2. Index extension and seed on dev

```bash
azd hooks run postprovision                  # runs 31_library_index (additive PUT) and 60_seed_library
```

Expected summary lines: `31_library_index pass (fields added: n)` and `60_seed_library pass` (or `skip` when already seeded).

## 3. UMKM happy path (phone viewport)

1. Open the web app on a phone (or devtools 390x844), Demo Login, choose Bu Sari (`t-umkm-busari`).
2. Bottom nav "Pustaka" > "Tambah foto" > pick the 20 files in `services/api/seed/library/validation/` plus the logo in the logo slot > "Unggah" (at most 3 taps).
3. Watch per-file upload bars, then the live timeline: cards appear under categories, counter "n dari 21 selesai". Toggle airplane mode for 10 s mid-run: the timeline resumes without duplicate cards.
4. Check within 2 minutes: 4 products in "Per produk"; duplicate badge on the burst shots; `IMG_blurry.jpg` banded "Perlu foto ulang" with an `RT-BLUR` tip; the staff photo shows the consent card; product photos show a cutout on a checkerboard.
5. Search "sambal botol merah": relevant assets first. Open a product photo > "Mirip ini": another angle of the same product in the top 5.
6. Merge two products, split one photo out, mark a hidden duplicate "bukan duplikat", set consent "Ya, sudah setuju". Try delete: refused with the demo read-only message.

## 4. Enterprise (console)

Switch tenant to Nusantara Prima, open `/console/library`, drag and drop 5 campaign visuals: categorized `campaign_visual`, same live progress. Sign in (Entra) as a Compliance-only member: no write controls; a direct PATCH through the Server Action returns `ROLE_FORBIDDEN`.

## 5. Isolation and privacy checks (live)

```bash
cd services/api && uv run pytest tests/library/test_cross_tenant.py -m live -q
```

Expected: tenant A cannot list, get, search, find similar, get read links for, edit, merge, split, set consent on, re-ingest or delete tenant B items (404); a raw index query from the api's query builder without context is impossible (constructor requires `TenantContext`).

Manual: in Search Explorer on `assets-idx`, a library document contains no blob paths, URLs, uploader or names.

## 6. Delete and purge (non-demo tenant)

Delete an asset as an owner of a non-demo test tenant; within 1 minute: blobs under `library/<assetId>/` are gone from `originals`, `library`, `cutouts`; the index key lookup returns 404; the Cosmos record is a tombstone; an audit entry `library.asset_deleted` exists.

## 7. Telemetry and cost

Application Insights: spans `jagarupa.library.ingest` with `jagarupa.tenant.id`, `jagarupa.run.id`, `jagarupa.library.assets`, per-step durations; run document `usage` totals; compute cost per photo from usage (target at or below about USD 0.01).

# Quickstart: validate Composer and Channel Export (009)

Validation guide only; implementation lives in tasks. There is no mock mode: live checks run against the real `dev` environment (RG `RG-RnD-JagaRupa`) with the demo tenant `t-umkm-busari`.

## Prerequisites

- Features 001 to 008 merged and deployed to `dev` (`azd up` done); api settings include Content Safety and Vision endpoints (002).
- The demo UMKM tenant has a confirmed Brand Kit, one product with a ready cutout and a valid halal certificate (seed), and the seeded demo campaign run with a picked candidate (006 replay seed) so live composition needs no new image call.
- Local: `bun install`, `cd services/api && uv sync`.

## 1. Contracts and catalog (PR, no Azure)

```bash
cd services/api
uv run pytest tests/contract -k "channel or composer or listing or validate or post_fix or layouts or events or openapi"
node scripts/lint-mcp-schemas.mjs
```

Expected: `channel_packs.yaml` validates against [contracts/channel-pack-catalog.v1.schema.json](contracts/channel-pack-catalog.v1.schema.json); 006 seed rows unchanged; 33 packs in 6 groups; 27 CH checks; composed-asset-input example validates against the 007 schema; event examples 001 to 009 validate; MCP schema has no combinators.

## 2. Deterministic Composer golden suite (PR, no Azure)

```bash
uv run pytest tests/composer -q
```

Uses fixture masters, cutouts, fonts and a fixture brand. Expected: exact sizes for every pack; files under each cap; empty overlay log for overlay-free packs; overlay boxes inside effective safe zones; legal text contrast at least 4.5:1; XMP `DigitalSourceType` present on generated-derived files and absent on Mode A and real-photo files; no GPS or camera EXIF; stable pixel hashes across two runs; `CMP-TXT-01` and `CMP-TXT-02` on the overflow fixtures.

## 3. Channel checks and validation service (PR fixtures, then `dev`)

```bash
uv run pytest tests/channels -q      # one positive and one negative fixture per code-decided CH id
```

On `dev` (manual, operator identity): call `POST /api/v1/channel-packs/validate` with [examples/validate-channel-spec.request.json](contracts/examples/validate-channel-spec.request.json) for a composed Tokopedia main image and for a prepared image with a phone number and a QR code. Expected: response validates against the response schema; CH-010 and CH-011 fail as BLOCKER on the prepared image; lineage checks report `not_evaluated` for raw bytes.

## 4. Live composition (`dev`, no image generation)

```bash
uv run pytest tests/live/test_composer_live.py -m live
```

Expected: composing the seeded candidate for `ig_feed_4x5`, `wa_status_9x16`, `shopee_main` and `gofood_menu` writes four files under the tenant's `assets/.../runs/<runId>/composed/`, each with a Content Safety result; the final gate returns a verdict other than `not_evaluated` with CH gates evaluated; `shopee_main` and `gofood_menu` show 0 image calls in `usage_ledger`.

## 5. Seller flow (phone, `dev`)

1. Sign in with demo login as `t-umkm-busari`, run a campaign with Instagram feed, WhatsApp Status and Shopee main (1 image run).
2. Open "Paket Listing": cards show previews, file facts, check status and the advice label on unverified packs; toggle "Tampilkan area aman" to see safe zones and the 3:4 grid crop.
3. There is no separate approve step: the export bar shows "Mengunduh atau membagikan berarti kamu menyetujui materi ini"; assets with an open BLOCKER stay locked; an open MAJOR item opens the confirmation sheet first.
4. With 010 installed (or the result approval set to `approved` in the dev seed for a smoke check): "Unduh semua" records the approval (method `zip`) on first use, then downloads a ZIP with `<channelId>.jpg`, `caption_id.txt` and `README_upload.txt`; "Bagikan ke WhatsApp" opens the share sheet with files on Android Chrome; on desktop the files download and a `wa.me` link opens with the caption.
5. "Cara upload" on `shopee_main` shows numbered steps.

## 6. Bank flow (removed)

Removed by descope (2026-09-30): no bank tenant, legal footers or co-brand layouts.

## 7. Cross-tenant negative tests (PR, no Azure)

```bash
uv run pytest tests/tenancy -k "listing_pack or composed or channel_validate"
```

Expected: tenant A gets 404 for tenant B's listing pack, asset links, ZIP, composed asset ids in validation and image refs (two fixture tenants).

## 8. End-to-end (merge to `main` or manual dispatch only)

`e2e/studio.spec.ts` (006 happy path, still 1 image run) additionally opens the listing pack, toggles the safe-zone overlay and asserts that the first ZIP download records the approval.

# Quickstart: Human Approval and Audit Trail (010)

Validation guide for the `dev` environment. There is no mock mode (constitution XIII). Quota-safe: at most 1 image run per section that needs a fresh result; sections 4 to 7 reuse results.

## Prerequisites

- Features 001 to 009 deployed to `dev` (`azd deploy`), demo login on, demo tenant `t-umkm-busari` seeded (001); an MII operator identity on `PLATFORM_OPS_ALLOWLIST` (013) for section 4.
- Audit chain genesis run once per tenant: `cd services/api && uv run python -m scripts.audit_genesis` (idempotent; prints `genesis seq=1` per tenant or `already chained`).
- Web: `bun install && bun run dev` against `dev` api through the BFF; api local runs use the operator's Entra login for Cosmos (no keys).

## 1. Contract tests (every PR, no Azure)

```bash
cd services/api && uv run pytest tests/contract -k "approval or audit" -q
```

Expected: workflow YAML equals `contracts/approval/approval-state-machine.v1.json`; exhaustive transition table test green; all 010 schemas and examples validate; merged 006 result and brief schemas keep earlier examples valid; OpenAPI snapshot diff clean; no schema combinators; audit immutability lint green (no update, upsert, patch or delete on the audit container outside the chain head); RFC 8785 hash vector test green.

## 2. UMKM seller approve by export and revise (US1)

1. Demo login, stay on `t-umkm-busari`, start one campaign with Instagram feed 4:5 and WhatsApp Status (1 image run) and wait for the result.
2. On a mobile Chromium, the result screen shows the download, "Unduh semua" and "Bagikan ke WhatsApp" actions with the note "Mengunduh atau membagikan berarti kamu menyetujui materi ini", and "Revisi"; there is no "Setujui" button.
3. Tap "Unduh semua"; if a MAJOR item shows, confirm it with a reason in the sheet. Expected: state `approved` (`getRunApproval`) with one decision `approve_by_export` method `zip`, the ZIP delivered (009), two asset audit records (`listAuditRecords`), library shows the approved assets as "Kampanye disetujui".
4. Open a second result (or an earlier run's result) and tap "Revisi" with chips "warna norak" and "teks kurang pas". Expected: `changes_requested`, Studio opens prefilled with feedback; starting a run there (optional, 1 image run) creates a request with `revisionOf`.

## 3. Bank flows (removed)

Removed by descope (2026-09-30): bank submit and Compliance review, separation of duties, waivers, Marketing sign-off and demo personas.

## 4. Operator audit access (013 operator area)

Sign in with an allowlisted operator identity (Entra ID), open `/ops/audit`, pick `t-umkm-busari` from the operator tenant list: records list, record detail, "Periksa ulang penuh" and JSON export work read-only; each call appends `audit.ops_accessed` to the tenant chain, visible to the owner in "Jejak Audit". A tenant session calling `/api/v1/ops/audit/*` gets `ROLE_FORBIDDEN`.

## 5. Audit viewer, export, chain (US3, US6)

1. As the owner of `t-umkm-busari` (demo login), open "Jejak Audit", filter by today, open a record: every FR-040 section present.
2. "Ekspor JSON": file validates against `audit-export.v1`; `chain.status` is `intact`. "Ekspor PDF": readable Bahasa PDF with the same hashes.
3. Tamper test on a dedicated test tenant only: `uv run python -m scripts.audit_tamper_drill --tenant t-test-chain --seed 200` (writes 200 entries through the service, then alters entry 120 and deletes entry 150 directly). Run "Periksa ulang penuh": reports first break at 120 (`content_changed`). The drill cleans up its tenant afterwards.
4. Purge dry run: `uv run python -m scripts.audit_purge --dry-run` lists 0 expired entries and writes nothing.

## 6. Notifications

After a run finishes on `t-umkm-busari`, the bell shows "Promo siap dicek" within 10 seconds and links to the result; mark it read. The approval queue was removed by the 2026-09-30 descope.

## 7. Cross-tenant suite (every PR for the in-process part, `dev` for the live part)

```bash
cd services/api && uv run pytest tests/tenancy -k approval -q
```

Expected: tenant A cannot get, list, decide, clear, export, verify, read notifications or audit records of tenant B, and tenant sessions cannot call operator audit operations; all return `NOT_FOUND` or empty lists identical to missing ids.

## 8. E2E (merge to `main` and manual dispatch only)

`bun run test:e2e -- --grep approval` extends the happy path: after the single image run, download the ZIP as the UMKM owner and assert the approval recorded with method `zip`; open the audit viewer and export JSON. No second image run.

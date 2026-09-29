# Quickstart: Human Approval and Audit Trail (010)

Validation guide for the `dev` environment. There is no mock mode (constitution XIII). Quota-safe: at most 1 image run per section that needs a fresh result; sections 3 to 7 reuse results.

## Prerequisites

- Features 001 to 009 deployed to `dev` (`azd deploy`), demo login on, demo tenants seeded (`t-umkm-busari`, `t-bank-nusantara-prima`) with the 010 demo personas `u-demo-rina` and `u-demo-sari` (`uv run python -m scripts.seed_demo` from `services/api`).
- Audit chain genesis run once per tenant: `cd services/api && uv run python -m scripts.audit_genesis` (idempotent; prints `genesis seq=1` per tenant or `already chained`).
- Web: `bun install && bun run dev` against `dev` api through the BFF; api local runs use the operator's Entra login for Cosmos (no keys).

## 1. Contract tests (every PR, no Azure)

```bash
cd services/api && uv run pytest tests/contract -k "approval or audit" -q
```

Expected: workflow YAML equals `contracts/approval/approval-state-machine.v1.json`; exhaustive transition table test green; all 010 schemas and examples validate; merged 006 result and brief schemas keep earlier examples valid; OpenAPI snapshot diff clean; no schema combinators; audit immutability lint green (no update, upsert, patch or delete on the audit container outside the chain head); RFC 8785 hash vector test green.

## 2. UMKM seller approve and revise (US1)

1. Demo login, stay on `t-umkm-busari`, start one campaign with Instagram feed 4:5 and WhatsApp Status (1 image run) and wait for the result.
2. On a mobile Chromium, the result screen shows "Setujui" and "Revisi". If a MAJOR item shows, confirm it with a reason.
3. Tap "Setujui". Expected: state `approved` (`getRunApproval`), listing pack download and share unlocked (009), two asset audit records (`listAuditRecords`), library shows the approved assets as "Kampanye disetujui".
4. Open a second result (or an earlier run's result) and tap "Revisi" with chips "warna norak" and "teks kurang pas". Expected: `changes_requested`, Studio opens prefilled with feedback; starting a run there (optional, 1 image run) creates a request with `revisionOf`.

## 3. Bank submit, review, separation of duties (US2, US4, US8)

1. Switch to `t-bank-nusantara-prima` (persona Rina), start one campaign (or reuse an existing completed run of that tenant) and open the result; "Ajukan ke Compliance".
2. As Rina, call approve through the UI: controls hidden; a direct Server Action call returns `APPROVAL_SELF_REVIEW_FORBIDDEN`; an audit entry `approval.self_review_refused` exists.
3. Switch persona to Sari; open "Antrean Persetujuan"; the request is listed with open MAJOR count.
4. In the review page: countersign the pending confirmation, waive the unconfirmed MAJOR with a reason, try the BLOCKER (no action; api returns `RULE_NOT_OVERRIDABLE`), then "Setujui". Expected: `approved`, export unlocked for eligible assets only, excluded asset stays locked.
5. Repeat with "Kembalikan" (comment 10 or more characters), then as Rina "Ajukan ulang" with a reply: round 2 in `in_review`.

## 4. Marketing final sign-off (US7)

As a real (non-demo) Admin of a test enterprise tenant, turn on "Wajib tanda tangan akhir Marketing" (demo sessions are refused). Submit and approve a request: `awaiting_signoff`; sign off as Marketing: `approved`. Verify the settings audit entry and that a request submitted before the change kept the old policy.

## 5. Audit viewer, export, chain (US3, US6)

1. As Sari, open "Jejak Audit", filter by today, open a record: every FR-040 section present.
2. "Ekspor JSON": file validates against `audit-export.v1`; `chain.status` is `intact`. "Ekspor PDF": readable Bahasa PDF with the same hashes.
3. Tamper test on a dedicated test tenant only: `uv run python -m scripts.audit_tamper_drill --tenant t-test-chain --seed 200` (writes 200 entries through the service, then alters entry 120 and deletes entry 150 directly). Run "Periksa ulang penuh": reports first break at 120 (`content_changed`). The drill cleans up its tenant afterwards.
4. Purge dry run: `uv run python -m scripts.audit_purge --dry-run` lists 0 expired entries and writes nothing.

## 6. Notifications and queue (US5)

Seed 25 requests in the bank demo tenant (`uv run python -m scripts.seed_approvals --tenant t-bank-nusantara-prima --count 25`, no model calls). As Sari, verify queue order, filters, overdue markers and paging; submit one more as Rina and verify Sari's unread count increases within 10 seconds.

## 7. Cross-tenant suite (every PR for the in-process part, `dev` for the live part)

```bash
cd services/api && uv run pytest tests/tenancy -k approval -q
```

Expected: tenant A cannot get, list, decide, clear, comment, export, verify, read notifications or audit records of tenant B; all return `NOT_FOUND` or empty lists identical to missing ids.

## 8. E2E (merge to `main` and manual dispatch only)

`bun run test:e2e -- --grep approval` extends the happy path: after the single image run, approve as the UMKM owner and assert the listing pack unlock; open the audit viewer and export JSON. No second image run.

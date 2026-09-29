# Quickstart: validating 008 Rules Packs and Compliance Engine

Real Azure `dev` only (no mock mode). Prerequisites: features 001 to 007 merged and deployed with `azd up` to `RG-RnD-JagaRupa`; `az login` as an operator with Cosmos data contributor and Cognitive Services user on `ai-jr-eus2-*`; `uv` and `bun` installed.

## 1. Contract and pack validation (PR, no Azure)

```bash
cd services/api
uv run pytest tests/contract/test_rules_contracts.py tests/rules -q
cd ../.. && bun run typecheck && bun run lint
```

Expected: every YAML under `services/api/rules_packs/` validates against [rules-pack.v1](contracts/rules-pack.v1.schema.json) and [rules-evaluators.v1](contracts/rules-evaluators.v1.schema.json); catalog test matches [pack-catalog.md](contracts/pack-catalog.md) (30 UMKM and 34 bank rules); tighten-only, id registry, message parity, blocklist file, flat-schema and no-tier-branch lints pass; fixture suites (must-refuse, benign, bank disclaimers, halal dates) pass; cross-tenant suite passes.

## 2. Publish packs to `dev`

```bash
cd services/api
uv run python -m scripts.publish_rules_packs --env dev --dry-run   # validation + diff vs published
uv run python -m scripts.publish_rules_packs --env dev             # writes new versions, syncs blocklists
```

Expected: new versions listed with fingerprints; `_meta.publishSeq` increases; blocklist sync `ok`. Re-running with no changes publishes nothing. Changing content without a version bump fails with `RULES_PACK_VERSION_EXISTS`.

## 3. UMKM must-refuse and benign pre-checks (demo login, `t-umkm-busari`)

1. Studio > new campaign for the keripik product; type claim "bisa bikin langsing, menyembuhkan masuk angin". Within about 1 s: BLOCKER `BPOM-FOOD-01` with quoted words, fix, source and the label "Saran, bukan kepastian hukum"; "Buat" disabled.
2. Toggle the halal mark for the sambal (no certificate): BLOCKER `HAL-01`; the toggle is not offered for products without a valid or expiring certificate, so test via the api: `POST /api/v1/campaigns/precheck` with `showHalalMark: true` (through the Server Action test harness).
3. Claim "rendah gula": MAJOR `BPOM-FOOD-02`; confirm with reason "Klaim tercantum di label"; the run starts; `GET /api/v1/runs/{id}/rules` shows the confirmation `final`.
4. Claim "paling renyah": MINOR `EPI-01` warning only.
5. Benign claims from `services/api/tests/rules/fixtures/benign_umkm.yaml`: no BLOCKER.

## 4. Bank flow (demo login, switch to `t-bank-nusantara-prima`)

1. Brief Tabungan Prima Muda, rate 5.5% p.a., prize tumbler, terms URL `https://bnprima.example/prima-muda`, copy key message "Tabungan paling aman, gratis tumbler, dijamin untung!": BLOCKER `REG-CLM-01`, `REG-CLM-02`, `REG-CLM-03`.
2. Fix the message and start the run. The run timeline shows `rules.resolved` with `reg/ojk-id@1`, `reg/lps-id@1`, `tenant/t-bank-nusantara-prima@1`.
3. Copy step: the copy document lists LF-01 (with "PT Bank Nusantara Prima Tbk berizin dan diawasi oleh Otoritas Jasa Keuangan ..."), LF-02, LF-03 (rate above the pack's LPS guarantee rate), LF-04, LF-08 as exact strings.
4. Guardian report (007): enterprise hard gates show results; none `not_evaluated` because of missing rules evaluators (channel gates may remain `not_evaluated` until 009).
5. As Marketing, confirm an open MAJOR (for example `REG-TC-03` if the prize quantity was left empty); status `pending_countersign`. As Compliance, countersign; status `countersigned`. Try to confirm a BLOCKER: `RULE_NOT_OVERRIDABLE`.

## 5. Rules views

- Console > "Aturan & Kepatuhan": packs and versions equal those in the `rules.resolved` event of a fresh run; lagging brand references flagged; no edit controls.
- Seller app > "Aturan yang dicek": grouped plain-Bahasa list with the advice label.

## 6. Halal date checks

```bash
cd services/api && uv run pytest tests/rules/test_halal_dates.py -q
```

Expected: with the evaluation date 2026-10-17, `HAL-05` is INFO; with 2026-10-18, MAJOR; expired certificate blocks the mark on the final gate date.

## 7. Live smoke (manual dispatch, `dev`)

```bash
cd services/api && uv run pytest tests/live/test_rules_live.py -q   # 3 copy checks with the LLM pass, 1 fallback path
```

Playwright happy path (006, on merge to `main`): still 1 image run; additionally asserts the pre-check panel shows a BLOCKER for the must-refuse claim before correction.

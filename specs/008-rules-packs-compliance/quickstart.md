# Quickstart: validating 008 Rules Packs and Compliance Engine

Real Azure `dev` only (no mock mode). Prerequisites: features 001 to 007 merged and deployed with `azd up` to `RG-RnD-JagaRupa`; `az login` as an operator with Cosmos data contributor, Cognitive Services user on `ai-jr-eus2-*`, Foundry Project Manager on `proj-jr-dev`, Search Service Contributor plus Search Index Data Contributor on `srch-jr-*` and Storage Blob Data Contributor on the storage account; `uv` and `bun` installed.

## 1. Contract and pack validation (PR, no Azure)

```bash
cd services/api
uv run pytest tests/contract/test_rules_contracts.py tests/rules -q
cd ../.. && bun run typecheck && bun run lint
```

Expected: every YAML under `services/api/rules_packs/` validates against [rules-pack.v1](contracts/rules-pack.v1.schema.json) and [rules-evaluators.v1](contracts/rules-evaluators.v1.schema.json); catalog test matches [pack-catalog.md](contracts/pack-catalog.md) (30 UMKM rules, 1 disclaimer template, playbook tags); tighten-only, id registry, message parity, blocklist file, flat-schema and no-tier lints pass; fixture suites (must-refuse, benign, UL-01 and registration text, halal dates) pass; playbook parser tests on recorded fixtures pass; cross-tenant suite passes.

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

## 4. In-run checks and confirmations (demo login, `t-umkm-busari`)

1. Start the keripik run for Instagram and Shopee. The run timeline shows `rules.resolved` with `global/umkm-id@1`, `reg/halal-id@1`, `reg/bpom-food-id@1`, `tenant/t-umkm-busari@1`.
2. Copy step: the copy document lists `UL-01` "Dibuat dengan AI" for the Instagram asset only, a `registration_text` directive with the P-IRT number from the profile and, for the keripik, a `halal_mark` directive.
3. Guardian report (007): UMKM hard gates show results; none `not_evaluated` because of missing rules evaluators (channel gates may remain `not_evaluated` until 009).
4. Confirm an open MAJOR from the result view; status `final`. Try to confirm a BLOCKER: `RULE_NOT_OVERRIDABLE`.

## 5. Rules views

- Seller app > "Aturan yang dicek": grouped plain-Bahasa list with the advice label; packs and versions equal those in the `rules.resolved` event of a fresh run; no edit controls.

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

## 8. UMKM playbook and "Tanya aturan" (`dev`)

```bash
azd hooks run postprovision   # 002 creates playbooks, ks-playbooks, kb-umkm-playbook, jr-kb-playbook-mcp; 008 step 55_umkm_playbook.py uploads content, resyncs, creates jr-playbook-agent, runs probes
uv run --project services/api python infra/tools/spike_s4_playbook.py --env dev   # S4: low and minimal retrieve, agent to KB MCP, probe set
```

Expected: knowledge source synchronized with 0 failed items; the probe report lists 6 probes with the expected rule id in the top 3 and 3 out-of-scope probes; the S4 report states which path works (`low`, or fallback `ga_minimal`) and which model the agent uses (`chat`, or fallback `kb-model`).

1. Studio > "Tanya aturan": ask "Boleh nggak saya tulis 'sehat untuk jantung' di iklan keripik?". The answer streams in Bahasa within about 8 s, cites "Panduan JagaRupa: Klaim kesehatan pada makanan" with `BPOM-FOOD-01`, and shows "Saran, bukan kepastian hukum".
2. On a `BPOM-FOOD-01` finding card, tap "Tanya aturan tentang ini": the panel opens with the rule as context and cites a section tagged `BPOM-FOOD-01`.
3. Ask "Berapa bunga deposito yang boleh saya iklankan?": the answer says the playbook does not cover it; no rule is invented.
4. Set `PLAYBOOK_AGENT_NAME` to a missing agent on the api (or disable the connection) and ask again: the answer arrives with "mode langsung".
5. Run a copy check whose copy contains a paraphrased cure claim: the finding carries a playbook citation; `GET /api/v1/runs/{id}/rules` shows `playbookCitations`.
6. Set `PLAYBOOK_ENABLED=false` and repeat the run: status `disabled` or `degraded`, timeline "Panduan aturan tidak tersedia", identical findings and verdict.
7. Verify in Application Insights that `jr.playbook.ask` spans carry no question or answer text and that no Cosmos document contains the question.

```bash
cd services/api && uv run pytest tests/live/test_playbook_live.py -q   # probe set via the ask endpoint (SC-013), one guided copy check
```


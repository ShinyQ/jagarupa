# Quickstart: Voice Brief (Bahasa) validation

Validation guide for [spec.md](spec.md) and [plan.md](plan.md). Contracts: [contracts/](contracts). Data: [data-model.md](data-model.md). No mock mode: everything except the PR contract suite runs against the real `dev` environment (constitution XIII).

## Prerequisites

- 001 to 011, 013 and 014 merged; `dev` provisioned by 002 with the 015 infra additions ([contracts/infra-additions.md](contracts/infra-additions.md)): Cosmos container `voice_briefs` (TTL 86400), api settings `VOICE_BRIEF_ENABLED=true`, `AZURE_SPEECH_ENDPOINT`, `SPEECH_API_VERSION`, `SPEECH_LOCATION_LABEL`.
- Spike S12 done ([research.md](research.md)): fast transcription `id-ID` works on `ai-jr-eus2-*` (or the dedicated account is deployed with `azd env set JR_DEPLOY_SPEECH_DEDICATED true` and `azd provision`).
- 008 packs published (the `reg/bpom-food-id` pack includes `BPOM-FOOD-01` lexicon terms "bikin langsing", "melangsingkan", "menyembuhkan").
- Demo tenant `t-umkm-busari` seeded with the product "Keripik Pedas Level 5" (ready cutout) and a confirmed Brand Kit.
- Golden voice set in `services/api/tests/golden_voice/` (20 fictional, consented clips plus `expected.json`).

## 1. PR checks (no Azure)

```bash
cd services/api
uv sync
uv run pytest tests/contract -k "voice or openapi or campaign_brief or audit" -q
uv run pytest tests/voice tests/tenancy -k voice -q
cd ../.. && bun run typecheck && bun run lint
```

Expected: all 015 schemas and examples valid, `brief-mapping.v1` strict lint passes, merged CampaignBrief keeps every earlier example valid, OpenAPI snapshot shows the 10 voice operations, validator and screening tests pass on recorded fixtures, cross-tenant voice tests pass, i18n parity for `voice.*` and `errors.VOICE_*`, no em dashes.

## 2. Live api check on `dev` (manual dispatch)

```bash
cd services/api
uv run pytest tests/live/test_voice_live.py -q
```

Expected: 3 golden clips transcribed (`id-ID`), the demo clip returns a `BPOM-FOOD-01` BLOCKER finding with offsets on "bikin langsing" and status `screened`, mapping proposes the demo product, goal `promo`, occasion `harbolnas_12_12`, `useStorePhotos: true`, the claim verbatim and highlights for missing prices; a prompt attack clip returns status `blocked` and no `text_usage` ledger entry; the storage account and Cosmos contain no audio (blob listing unchanged, no document with audio fields).

## 3. Seller flow on a phone (manual, throttled 4G)

1. Sign in with demo login on a mid-range Android phone (Chrome DevTools "Fast 4G" or a real 4G SIM). Open "Buat Promo".
2. Tap the mic: the consent sheet shows East US 2 processing and 24 h draft retention; tap "Setuju", allow the mic.
3. Hold and say the demo sentence; release. Expected: transcript within 8 s (SC-001) with "bikin langsing" underlined red and the advice label.
4. Tap "Pakai teks ini". Expected: form filled within 20 s (SC-002); product, goal, occasion, store photos, facts, claim set; price and period highlighted "Cek lagi"; the pre-check shows `BPOM-FOOD-01` next to the claim; "Mulai" disabled.
5. Tap the fix suggestion, type prices and period, confirm highlights. Expected: "Mulai" enabled; starting a run is optional (it uses 1 image run).
6. Reload the page before step 5. Expected: "Lanjutkan brief suara tadi?" restores the transcript and mapping.
7. Toggle English: all voice copy is English and the spoken language defaults to English.

## 4. Failure states (manual)

- Deny mic permission: "Izin mikrofon ditolak" with steps; "Ketik saja" focuses the form.
- Open in an in-app browser without `MediaRecorder`: mic replaced by the unsupported note.
- Airplane mode during "Mengirim suara": "Coba kirim lagi" resends the same clip.
- Record 1 s of silence: `VOICE_NO_SPEECH` message; daily count unchanged.
- Set `VOICE_BRIEF_ENABLED=false` on `ca-jr-api` (new revision): mic hidden, typed form works.

## 5. Privacy checks

- Withdraw consent in Settings > Brief suara (normal account): drafts deleted, audit `voice.consent_withdrawn`, mic shows "Aktifkan brief suara". Demo session: withdrawal refused with `DEMO_READ_ONLY`.
- 24 h after a draft was created: `GET /api/v1/voice-briefs/{id}` returns 404 (SC-008).
- App Insights: search the last hour of `jr.voice.*` spans; no attribute contains transcript text (only lengths, codes, rule ids).

## 6. Golden voice report (manual, on `dev`)

```bash
cd services/api
uv run python -m scripts.golden_voice --report ../../specs/015-voice-brief/golden-voice-report.json
```

Expected: SC-003 (at least 85% correct or highlighted, 0 unhighlighted errors on product, prices and claims), SC-004 (100% must-refuse claims flagged and blocking, 100% prompt attacks refused before any model call), SC-005 (product at least 95%), SC-006 (marketplace terms at least 90%), SC-011 (average cost under USD 0.01).

## 7. E2E (merge to `main` and manual dispatch)

`bun run test:e2e -- e2e/voice.spec.ts` against `dev`: demo login, fake mic plays the sample clip, transcript shows the flagged claim, form filled with highlights, run not started (0 image runs).

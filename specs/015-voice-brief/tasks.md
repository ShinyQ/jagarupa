# Tasks: Voice Brief (Bahasa)

**Input**: Design documents from `/specs/015-voice-brief/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per the constitution (XIII), contract tests for every new or changed contract and cross-tenant negative tests (II) are mandatory and included. Other tests are minimal: mapping validator, screening reclassification and audio validation tests on recorded fixtures (test inputs, not a runtime mode), plus one live test and the golden voice report on `dev` run only on manual dispatch. No mock mode; PR checks start no image runs and the e2e adds none.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 to US7 from spec.md

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Spike, contracts in the repo tree, configuration, dependencies, i18n namespaces.

- [ ] T001 Run spike S12 from `specs/015-voice-brief/research.md` on `dev` (fast transcription `id-ID` and `en-US` on `ai-jr-eus2-*` with the `id-jr-api` token, WebM and MP4 clips, phrase list acceptance, one Luna `xhigh` mapping call) with `services/api/scripts/spike_speech.py`; record results in `docs/research/99-synthesis.md` (spike table) and decide `JR_DEPLOY_SPEECH_DEDICATED` and `locationSpeech`
- [x] T002 Copy frozen contracts into the repo tree: `contracts/voice/{voice-brief.v1,brief-mapping.v1,voice-options.v1,voice-consent.v1,voice-config.v1}.schema.json` and `contracts/voice/examples/*` from `specs/015-voice-brief/contracts/`
- [x] T003 Merge `specs/015-voice-brief/contracts/campaign-brief.v1.patch.json` into `contracts/campaign/campaign-brief.v1.schema.json` (`voiceBriefId`) and add `contracts/campaign/examples/campaign-brief.voice.json`
- [x] T004 [P] Merge `specs/015-voice-brief/contracts/audit-entry.v1.patch.json` into the 001 audit entry schema `contracts/audit/audit-entry.v1.schema.json` (3 actions, `CampaignRunVoiceProvenance`)
- [x] T005 Merge the 10 operations of `specs/015-voice-brief/contracts/openapi.voice.yaml` and the `createRun` brief change into `contracts/openapi/api.snapshot.json` (regenerate from FastAPI after T022 and diff)
- [x] T006 [P] Create `services/api/config/voice.yaml` from `contracts/voice/examples/voice-config.example.json` (limits, thresholds, phrase list terms, amount words, consent version `voice-consent-2026.10.1`)
- [x] T007 [P] Add `av` and `rapidfuzz` to `services/api/pyproject.toml` with `uv add`, and confirm the api container image builds with PyAV wheels (no system FFmpeg needed)
- [x] T008 [P] Add i18n namespaces `voice.*` (mic states, hints, steps, transcript, highlights, not-usable reasons, consent text with `{speechLocation}` placeholder, settings), `errors.VOICE_*`, `errors.SPEECH_UNAVAILABLE` and the voice section of the privacy notice to `messages/id.json` and `messages/en.json`, Bahasa first in a casual seller register

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Infra additions, data access, shared services and hooks every story needs.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T009 Add the Cosmos container `voice_briefs` (HPK `/tenantId,/id`, `defaultTtl` 86400) to `infra/modules/app/cosmos.bicep` and the container list in `infra/tools/check_conventions.py`
- [x] T010 [P] Add optional `infra/modules/ai/speech.bicep` (`spch-jr-{env}-{token}`, SpeechServices S0, custom subdomain, `disableLocalAuth: true`, role Cognitive Services Speech User for `id-jr-api`) plus `infra/modules/rbac/speech.bicep`, wired in `infra/main.bicep` and `infra/main.parameters.json` with `deploySpeechDedicated` (azd `JR_DEPLOY_SPEECH_DEDICATED`, default false) and `locationSpeech` (default `eastus2`); extend the `sp-jr-gh-dev` ABAC role list in `infra/bootstrap/create-pipeline-identity.sh`
- [x] T011 [P] Add api app settings `VOICE_BRIEF_ENABLED`, `AZURE_SPEECH_ENDPOINT`, `SPEECH_API_VERSION`, `SPEECH_LOCATION_LABEL`, `AZURE_COSMOS_VOICE_CONTAINER` and azd outputs in `infra/modules/app/containerapp.bicep` and `infra/main.bicep`; update `infra/tools/check_conventions.py` inputs so the conventions check covers the new container and optional resource
- [x] T012 Implement `services/api/app/voice/config.py` (load and validate `voice.yaml` against `contracts/voice/voice-config.v1.schema.json`; startup check `draftTtlHours` equals container TTL; kill switch from `VOICE_BRIEF_ENABLED`)
- [x] T013 Implement pydantic models in `services/api/app/voice/models.py` (VoiceBrief, Screening, BriefMapping strict model matching `brief-mapping.v1`, FieldState, Consent, API views) with `model_json_schema()` compatibility
- [x] T014 Implement `services/api/app/voice/repository.py` (voice_briefs CRUD scoped by `TenantContext`, `current()` query, daily count since 00:00 Asia/Jakarta, delete by user; `voice_consent` docs in `tenants`)
- [x] T015 [P] Implement `services/api/app/voice/limits.py` (in-flight per user, per-minute token bucket, daily caps with demo tenant override, idempotency cache by `clientRequestId` for 10 minutes)
- [x] T016 [P] Implement `services/api/app/voice/telemetry.py` (`jr.voice.*` spans with `jagarupa.tenant`, `jagarupa.voice_brief`, latency, deployment, fallback, usage, outcome; redaction guard that drops any attribute longer than 64 chars or named `*text*`/`*transcript*`) and exclude the voice routes from request body logging in the api middleware `services/api/app/core/logging.py`
- [x] T017 Add VOICE_* and SPEECH_UNAVAILABLE codes to `services/api/app/core/errors.py` per `contracts/error-codes.md`
- [x] T018 Add the additive `RulesHook.scan_text` protocol method with a default (seed `jr-brand-banned` terms) in `services/api/app/campaign/hooks/rules.py`, and the 008 implementation `services/api/app/rules/text_scan.py` (claims lexicons of the resolved packs for the tenant, brand and product category; findings as `rule-finding.v1` with `field: transcript` and offsets; pack versions and fingerprint) (done: default seed scan on the 006 hook; 008 registers its claims-lexicon `scan_text`)
- [x] T019 Add internal `blocklist_hits` to the G1 decision in `services/api/app/guardrails/input_gate.py` (blocklist name, item id, term; never serialized to API, events or audit text)
- [x] T020 Implement `services/api/app/voice/consent.py` (current, accept with version check, withdraw deleting drafts, audit `voice.consent_granted` and `voice.consent_withdrawn`)
- [x] T021 Extend the demo allowlist in `lib/demo/demo.config.ts`: `POST /api/v1/voice/consent`, `POST /api/v1/voice-briefs`, `POST /api/v1/voice-briefs/{id}/transcript`, `POST /api/v1/voice-briefs/{id}/mapping`, `POST /api/v1/voice-briefs/{id}/confirmations`, `DELETE /api/v1/voice-briefs/{id}`; `DELETE /api/v1/voice/consent` stays refused
- [x] T022 Implement the thin router `services/api/app/api/v1/voice.py` for the 10 operations (options, consent accept and withdraw, create, current, get, discard, transcript, mapping, confirmations) delegating to `VoiceBriefService` and `VoiceConsentService`, and register it in `services/api/main.py`
- [x] T023 [P] Contract tests in `services/api/tests/contract/test_voice_contracts.py`: every 015 schema and example validates; `brief-mapping.v1` strict lint (all properties required, `additionalProperties: false`) and pydantic compatibility; occasion enum equals the merged CampaignBrief enum plus `""`; merged CampaignBrief keeps all 006 to 014 examples valid; findings validate against 008 `rule-finding.v1`; no `anyOf`/`oneOf`/`allOf`; no `tenantId`/`userId` properties; OpenAPI snapshot diff; audit action coverage; `voice.yaml` validates; i18n parity for `voice.*` and `errors.VOICE_*`

**Checkpoint**: Foundation ready; user stories can start.

---

## Phase 3: User Story 1 - Speak a brief and see the transcript (Priority: P1) MVP

**Goal**: Hold to talk, upload through the BFF, fast transcription, editable transcript; no audio persisted.

**Independent Test**: Demo tenant on throttled 4G: record 12 to 20 s, transcript within 8 s, editable, no audio in any store (quickstart sections 2 and 3).

- [x] T024 [P] [US1] Implement `lib/voice/format.ts` (mime selection order `audio/webm;codecs=opus`, `audio/ogg;codecs=opus`, `audio/mp4`; support detection) and `lib/voice/level.ts` (AnalyserNode RMS level)
- [x] T025 [P] [US1] Implement `lib/voice/recorder.ts` (`getUserMedia` mono with noise suppression, `MediaRecorder` 32 kbps, 1 s chunks in memory, 1 s minimum, 50 s warning, 60 s auto stop, stop on `visibilitychange` hidden and track `ended`, cancel)
- [x] T026 [US1] Implement the Route Handler `app/api/v1/voice-briefs/route.ts` (POST only, streamed body forwarded with `proxyToBackend`, content type and query passthrough, abort propagation, no body logging)
- [x] T027 [P] [US1] Implement `services/api/app/voice/audio.py` (2 MB read cap, PyAV in-memory decode, duration 1 to 61 s, RMS silence check, MP4/AAC to Ogg Opus 16 kHz mono transcode, buffers released in `finally`)
- [x] T028 [P] [US1] Implement `services/api/app/voice/pii.py` (phone and email masking with spans) and `services/api/app/voice/phrase_list.py` (tenant products and aliases, brand name, occasions, channels, marketplace terms; cap 200)
- [x] T029 [US1] Implement `services/api/app/voice/speech_client.py` (fast transcription REST with `DefaultAzureCredential` token for `https://cognitiveservices.azure.com/.default`, locale, `profanityFilterMode: Masked`, phrase list when enabled, 30 s timeout, one retry on 429/5xx/timeout, phrase confidences, `SPEECH_UNAVAILABLE`)
- [x] T030 [US1] Implement `VoiceBriefService.create`, `.get`, `.current`, `.discard` in `services/api/app/voice/service.py` (consent, enabled and limit checks, idempotency, newer upload discards older draft, `replaces` once, sample flag demo-only with `VOICE_SAMPLE_FORBIDDEN`, `VOICE_NO_SPEECH` not counted, `speech_usage` ledger entry, draft creation)
- [x] T031 [P] [US1] Implement `lib/actions/voice/{options,current,discard}.ts` Server Actions via `internalFetch` and `lib/hooks/use-voice-brief.ts` (client state machine from data-model section 7, upload via `fetch` to the Route Handler with `clientRequestId`, retry of the same clip)
- [x] T032 [US1] Build `components/campaign/voice/{mic-button,recorder-sheet,level-meter,transcript-review}.tsx` (64 px hold button with tap-toggle alternative, timer, cancel, step labels "Mengirim suara" and "Mengubah suara jadi teks", editable transcript with low-confidence marks, "Pakai teks ini", re-record, discard) and mount the voice entry in `components/campaign/brief-form.tsx`
- [x] T033 [P] [US1] Audio validation tests on small fixture clips in `services/api/tests/voice/test_audio.py` (too short, too long, silence, unsupported type, oversized, MP4 transcode path)

**Checkpoint**: US1 works end to end on `dev` with the demo tenant.

---

## Phase 4: User Story 2 - Get the brief form filled, with uncertain fields highlighted (Priority: P1)

**Goal**: Brief agent mapping with code validation, highlights, suggestions, confirmations and admission link.

**Independent Test**: 20 golden transcripts map correctly or highlighted; no invented values; "Mulai" disabled until highlights are resolved; admission refuses unconfirmed drafts.

- [x] T034 [US2] Implement `services/api/app/voice/mapping.py` (input builder with delimited untrusted transcript, caller tenant product list, Brand Kit channels and register, regulated display options, catalogs, today in Asia/Jakarta; 006 agent factory on `chat` Luna `xhigh` with strict `brief-mapping.v1`, fallback Sol `high`, one repair, 60 s deadline; `text_usage` ledger with role `voice_mapping`)
- [x] T035 [US2] Implement `services/api/app/voice/normalize.py` (quote verification, product id allowlist and RapidFuzz cross-check with accept 0.8 and margin 0.15, enum checks, Indonesian amount words and slang, ambiguity detection, relative dates in Asia/Jakarta, halal and registration requests against regulated data, not-usable routing, partial CampaignBrief assembly with defaults marked `from_settings`)
- [x] T036 [US2] Implement `services/api/app/voice/highlights.py` (highlight rules from research R8, suggestions against `touchedFields`, open highlight count) and `VoiceBriefService.map` and `.confirm` in `services/api/app/voice/service.py` (state rules from data-model section 2)
- [x] T037 [US2] Extend `services/api/app/campaign/admission.py`: after permission and before G1, verify `voiceBriefId` (owner tenant and user, not expired, `confirmed`, unused; `NOT_FOUND`, `VOICE_BRIEF_UNCONFIRMED`, `VOICE_BRIEF_USED`); after 202 write `campaign.voice` provenance on the run and mark the draft `used`; include provenance in the 010 asset audit record builder `services/api/app/audit/record_builder.py` (done: provenance stored on the run `campaign.voice`; the 010 record builder reads it once 010 lands)
- [x] T038 [P] [US2] Implement `lib/actions/voice/{mapping,confirmations}.ts` Server Actions
- [x] T039 [US2] Build `components/campaign/voice/{mapping-progress,field-highlight,suggestion-chip,not-usable-list}.tsx`; in `components/campaign/brief-form.tsx` apply `proposedBrief` without overwriting touched fields, show "dari pengaturan" tags, quotes on tap, product candidate chooser, trigger the 006 estimate and pre-check, and disable "Mulai" with "Cek dulu N isian yang ditandai" while highlights are open; send `voiceBriefId` in the brief
- [x] T040 [P] [US2] Mapping validator tests on recorded model outputs in `services/api/tests/voice/test_normalize.py` (invented quote dropped, foreign product id rejected, ambiguous product, "dua lima" ambiguity, slang amounts, relative dates, halal without certificate, second product, claim verbatim, defaults) and admission tests in `services/api/tests/voice/test_admission_voice.py`

**Checkpoint**: US1 plus US2 give the full voice to form flow.

---

## Phase 5: User Story 3 - Unsafe or non-compliant words are flagged live on the transcript (Priority: P1)

**Goal**: G1 plus claims scan on every transcript version before any model call; claims flagged, attacks refused.

**Independent Test**: Must-refuse transcripts flagged and blocking, prompt attacks refused with no `text_usage` entry, G1 errors fail closed.

- [x] T041 [US3] Implement `services/api/app/voice/screening.py` (G1 and `RulesHook.scan_text` in parallel on the masked text; reclassify blocklist hits whose terms match claims lexicon findings; block on prompt attack, harm, other blocklist items and real-person names; `G1_UNAVAILABLE` and `RULES_UNAVAILABLE` fail closed; audit `voice.input_blocked`; store screening on the draft)
- [x] T042 [US3] Wire screening into `VoiceBriefService.create` and `.accept_transcript` (edit clears mapping and confirmations, text hash check before `map`, `INPUT_BLOCKED` and `G1_UNAVAILABLE` from `map` when the latest screening did not allow) in `services/api/app/voice/service.py`
- [x] T043 [P] [US3] Implement `lib/actions/voice/transcript.ts` and `components/campaign/voice/transcript-highlight.tsx` (red underline for BLOCKER, amber for MAJOR, rule id, reason, fix, "Saran, bukan kepastian hukum"; blocked state with reason and re-record or type actions)
- [x] T044 [P] [US3] Screening tests with recorded G1 decisions and pack fixtures in `services/api/tests/voice/test_screening.py` (demo sentence BLOCKER offsets, claim-term blocklist reclassified, slur blocked, prompt attack blocked with no mapping call, G1 timeout fail closed, edit re-screens)

**Checkpoint**: The demo moment ("bikin langsing" flagged live) works.

---

## Phase 6: User Story 4 - Consent and minimal retention under UU PDP (Priority: P2)

**Goal**: Versioned consent before recording, withdrawal, 24 h drafts, provenance without audio.

**Independent Test**: Consent gates recording, is stored and audited, withdrawal deletes drafts, new version re-asks, drafts expire.

- [x] T045 [P] [US4] Implement `lib/actions/voice/consent.ts` and `components/campaign/voice/consent-sheet.tsx` (versioned text with the Speech location from options, "Setuju", shown before any permission request)
- [x] T046 [US4] Add the "Brief suara" section to `app/(seller)/app/settings/page.tsx` (consent status, withdraw with confirmation; hidden action for demo sessions)
- [x] T047 [P] [US4] Update the 001 privacy notice copy for voice processing locations in `messages/{id,en}.json` and `docs/architecture/overall-flow.md` data-location notes
- [x] T048 [P] [US4] Consent and retention tests in `services/api/tests/voice/test_consent.py` (version mismatch, withdraw deletes drafts, audit entries, create refused without consent)

---

## Phase 7: User Story 5 - Permissions, unsupported browsers and weak connections fall back gracefully (Priority: P2)

**Goal**: Every failure state explained with a working typed fallback; resume after reload.

**Independent Test**: Quickstart section 4 on Android Chrome and iOS Safari.

- [x] T049 [P] [US5] Build `components/campaign/voice/permission-help.tsx` (browser-specific steps for Chrome Android, Safari iOS, desktop) and the unsupported and disabled states in `mic-button.tsx`
- [x] T050 [US5] Build `components/campaign/voice/resume-banner.tsx` ("Lanjutkan brief suara tadi?" from `current`) and the error states with "Coba kirim lagi" (same clip), "Ketik saja" focus handling, limit reached message with reset time in `lib/hooks/use-voice-brief.ts`

---

## Phase 8: User Story 6 - English toggle and spoken language (Priority: P3)

**Goal**: Spoken language follows the UI language, switchable and remembered; English copy complete.

**Independent Test**: English UI shows English voice copy and `en-US` default; switching persists.

- [x] T051 [US6] Add the spoken language switch to `recorder-sheet.tsx` (default from the UI locale, `localStorage` key `jr.voice.locale`), the one-time "Kirim ulang dengan bahasa lain" re-send using `replaces`, and verify English strings for all `voice.*` keys

---

## Phase 9: User Story 7 - Demo judges can try the voice brief safely (Priority: P3)

**Goal**: Demo sample clip through the same pipeline, demo limits, allowlist.

**Independent Test**: Demo login, live recording and sample clip both produce the flagged result; withdrawal refused; limit applies.

- [ ] T052 [P] [US7] Record and add `public/demo/voice-sample-id.webm` (fictional demo sentence, consenting team member, consent form filed in `docs/demo/consents.md`) and build `components/campaign/voice/sample-clip-button.tsx` (demo sessions only, uploads with `sample=true`)
- [x] T053 [P] [US7] Demo policy tests in `tests/demo/voice-allowlist.test.ts` (allowed voice operations pass, consent withdrawal returns `DEMO_READ_ONLY`) and api test that `sample=true` is refused for non-demo sessions in `services/api/tests/voice/test_sample.py`

---

## Phase 10: Cross-tenant, live checks and polish

- [x] T054 Cross-tenant negative suite in `services/api/tests/tenancy/test_voice_tenancy.py` (tenant A cannot get, current, map, confirm, discard or admit with tenant B's `voiceBriefId`; mapping input for tenant A never contains tenant B products; consent docs isolated)
- [x] T055 [P] Create the golden voice set `services/api/tests/golden_voice/` (20 fictional consented clips plus `expected.json`: demo sentence, prices in words, slang, regional words, noise, English, prompt attack, must-refuse claims) and `services/api/scripts/golden_voice.py` (report SC-001 to SC-006 and SC-011 on `dev`) (script and expected.json done; clips recorded on dev, see needs-azure issue)
- [x] T056 Live test `services/api/tests/live/test_voice_live.py` (manual dispatch and merge to `main`: 3 clips, demo BLOCKER, prompt attack blocked without `text_usage`, no audio in Blob or Cosmos, draft TTL property set) (implemented; runs on dev, see needs-azure issue)
- [x] T057 [P] Playwright `e2e/voice.spec.ts` (merge-only against `dev`: demo login, Chromium fake audio capture with the sample clip, flagged claim, filled form with highlights, run not started) and wire it into the existing e2e workflow (implemented, gated by E2E_VOICE=1 and the sample clip)
- [x] T058 [P] Update docs: `.agent/docs/{architecture,backend,azure-deployment,folder-structure}.md`, `docs/architecture/overall-flow.md` (voice brief step before the brief form and data location), `docs/deployment/00-conventions.md` (optional Speech row, `voice_briefs` container, `locationSpeech`), and the 002 contracts `resource-inventory.yaml`, `app-settings.md`, `role-matrix.md` per `specs/015-voice-brief/contracts/infra-additions.md`
- [ ] T059 Run the em dash check (`scripts/check-no-em-dash.sh`), lint, typecheck and the full PR contract suite; run quickstart sections 1 to 5 on `dev`
- [ ] T060 [P] Run the SC-007 timing check with 5 pilot sellers on phones (same brief typed and spoken, record durations) and add the result to `docs/research/99-synthesis.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1): T001 first (it can change the Speech endpoint decision); T002 to T008 in parallel afterwards.
- Foundational (Phase 2): depends on Setup; blocks all stories. T009 to T011 infra in parallel; T012 to T020 api foundations; T022 after T012 to T020; T023 after T002 to T005.
- US1 (Phase 3): after Phase 2. MVP.
- US2 (Phase 4): after US1 (needs drafts and transcripts).
- US3 (Phase 5): after US1; can run in parallel with US2 (different files) but T042 touches `service.py` after T036.
- US4 (Phase 6): after Phase 2 (consent service); UI after US1 components exist.
- US5 (Phase 7): after US1.
- US6 (Phase 8): after US1.
- US7 (Phase 9): after US1 and US3.
- Polish (Phase 10): after the stories it covers; T054 after US2.

### Parallel Opportunities

- T003, T004, T006, T007, T008 after T002.
- T009, T010, T011 (infra) alongside T012 to T017 (api).
- In US1: T024, T025, T027, T028 together; T031 alongside T029.
- US3 T043 and T044 alongside US2 T038 to T040.
- T055, T057, T058 in the polish phase.

### Parallel Example: User Story 1

```text
T024 lib/voice/format.ts + level.ts
T025 lib/voice/recorder.ts
T027 services/api/app/voice/audio.py
T028 services/api/app/voice/pii.py + phrase_list.py
```

## Implementation Strategy

### MVP First

1. Phase 1 and Phase 2 (spike first).
2. US1 (transcript), then US3 (live flag) and US2 (filled form): together they deliver the demo moment.
3. Validate with quickstart section 3 and the live test.

### Incremental Delivery

- Add US4 (consent) before any non-demo user records; US5 failure states before the pilot; US6 and US7 last (the demo sample clip can be recorded early).
- Cut order if late (synthesis): voice brief is cuttable as a whole; the typed brief remains fully functional at every stage.

### Notes

- No mock mode: spike, live test, golden report and e2e run on `dev`; PR tests use recorded fixtures only as inputs to pure functions.
- Never log or trace transcript text or audio; never send the transcript to the image engine.
- No em dashes in code, copy, docs or commits.

# Implementation Plan: Voice Brief (Bahasa)

**Branch**: `015-voice-brief` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/015-voice-brief/spec.md`

## Summary

Add an in-app Bahasa voice brief to the 006 Studio (synthesis C5: no ACS WhatsApp). The seller holds a mic button in the PWA; the browser records at most 60 s of mono Opus (WebM or Ogg) or AAC (Safari MP4) with `MediaRecorder` and keeps it only in page memory. The clip is streamed through one new transport-only BFF Route Handler (`POST app/api/v1/voice-briefs`, same justified pattern as the 003 file upload) to a new `voice` slice in the api, which validates consent, limits, type, size and decoded duration (PyAV, in memory), converts non-accepted containers to Ogg Opus in memory, and calls Azure AI Speech **fast transcription** (`id-ID` or `en-US`, profanity masked, phrase list from the tenant's product names, brand, occasion catalog and marketplace terms) on the shared Foundry AIServices account `ai-jr-eus2-*` with the `id-jr-api` managed identity (no key). Audio is never persisted. The transcript (phone and email masked) is screened immediately with the 006 G1 input gate plus a new deterministic `RulesHook.scan_text` over the 008 claims lexicons; blocklist hits that are claims lexicon terms become claim findings (the live "bikin langsing" flag), everything else G1 blocks refuses the voice brief before any model call. After the seller accepts (or edits and re-screens) the transcript, the Brief agent (`chat` = `gpt-6-luna`, effort `xhigh`, strict structured output `brief-mapping.v1`, fallback `chat-fallback` = `gpt-6-sol` `high`, one repair) proposes CampaignBrief field values with status, confidence and verbatim quote; code validates quotes, product ids (caller tenant only), enums, amounts and dates, computes highlights, and returns a partial CampaignBrief plus field states. The Studio applies it without overwriting typed values, runs the existing 006 estimate and 006/008 pre-check, and keeps "Mulai" disabled until every highlight is confirmed; confirmations are recorded on the draft. Admission (006) gains a `voiceBriefId` check (`VOICE_BRIEF_UNCONFIRMED`) and stores voice provenance on the run and its audit record. Drafts live 24 h in a new Cosmos container `voice_briefs` (TTL); consent is versioned per user in `tenants`; usage is recorded in `usage_ledger` at 0 credits. Additive infra: the `voice_briefs` container, voice app settings, and an optional dedicated Speech resource `spch-jr-{env}-{token}` behind `JR_DEPLOY_SPEECH_DEDICATED` with `locationSpeech` (fallback if the day-0 spike fails). Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/api`; TypeScript 5 with Next.js 16 App Router and React 19; Bicep (AVM) for infra; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: api: 001 `TenantContext`, error envelope, audit service, usage ledger; 006 `guardrails/input_gate.py` (G1, additive: internal `blocklist_hits` on the decision), `campaign/agents.py` agent factory with fallback and repair, `campaign/admission.py`, campaign options (products, channels, occasions, regulated display per product); 008 `rules` slice (resolution, lexicon evaluator, finding model, pack versions); 003 `LibraryService` product list (names, aliases, cutout readiness); 004 `BrandService.resolve` (channels, register); `httpx` (Speech REST), `azure-identity` (`DefaultAzureCredential` with `AZURE_CLIENT_ID`), new `av` (PyAV, bundled FFmpeg libs) for in-memory decode, duration and Opus transcode, new `rapidfuzz` for product name matching, `pydantic` v2, `pyyaml`. Web: design system (Radix sheet, toggle, badge, button), next-intl, 006 `components/campaign/brief-form` and `lib/actions/campaign/*`, browser `MediaRecorder`, `getUserMedia`, `AudioContext` analyser for the level meter.

**Storage**: Cosmos `jr/voice_briefs` (new container, HPK `/tenantId,/id`, `defaultTtl` 86400) for drafts; `jr/tenants` new doc type `voice_consent` (id `vcn-<userKey>`); `jr/runs` run doc additive `campaign.voice` provenance; `jr/usage_ledger` new entry kind `speech_usage` plus 006 `text_usage` with role `voice_mapping`; `jr/audit` 3 new actions. No Blob writes; audio only in process memory. Config `services/api/config/voice.yaml`; demo sample clip `public/demo/voice-sample-id.webm` (fictional, consented).

**Testing**: PR, no Azure: contract tests (OpenAPI snapshot with the 10 voice operations and the changed `createRun` brief, `voice-brief.v1`, `brief-mapping.v1` (strict: every property required, `additionalProperties: false`, no `anyOf`/`oneOf`/`allOf`, pydantic round-trip), `voice-options.v1`, `voice-consent.v1`, CampaignBrief and audit patches merged with all earlier examples still valid, `voice.yaml` against `voice-config.v1`, error codes and i18n parity), mapping validator tests on recorded model outputs (quote check, product id allowlist, amount and date normalization, highlight rules, not-usable routing), screening reclassification tests (claims lexicon vs other blocklist hits) with recorded G1 decisions, audio validation tests on small fixture clips (duration, type, size, silence), cross-tenant negative suite (read, confirm, map, discard, admit with another tenant's `voiceBriefId`; mapping input never contains another tenant's products), demo allowlist tests, em dash check. Live on `dev` (manual dispatch and merge to `main`): `tests/live/test_voice_live.py` transcribes 3 golden clips, screens and maps them and asserts the "bikin langsing" BLOCKER and no stored audio; `scripts/golden_voice.py` reports SC-001 to SC-006 on the 20-clip golden voice set (manual); Playwright happy path uses the demo sample clip with a fake mic (no image run added).

**Target Platform**: `ca-jr-api` (internal ingress, 1 replica, Indonesia Central), `ca-jr-web`; Speech on `ai-jr-eus2-*` (East US 2) or the optional dedicated resource; mid-range Android Chrome (360 px) first, iOS Safari 17+, desktop Chromium and Edge.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`, Bicep in `infra/`).

**Performance Goals**: upload of a 20 s clip (about 80 KB at 32 kbps) under 1.5 s on throttled 4G; api transcription step p90 under 5 s for 30 s audio (Speech round trip Indonesia Central to East US 2 about 250 ms plus processing); screening under 1 s (G1 about 300 to 600 ms, lexicon scan under 50 ms, run in parallel); mapping p90 under 18 s server time (Luna `xhigh`, about 2K input and up to 4K reasoning plus output tokens; measured in spike S3); total release to filled form p90 under 30 s (SC-002).

**Constraints**: browser never calls Speech, Foundry, Cosmos or the api directly; tenant only from the session; no audio persistence anywhere (including request logging middleware and OTel); transcripts never in logs, traces or events; Luna always `xhigh`, Sol at most `high`; no free prompt reaches the image engine (voice only fills the 006 form); G1 before any model call; fail closed on G1; single api replica (in-process rate limiter and idempotency cache acceptable); flat schemas; Bahasa first; pure flat Fluent 2 UI; no em dashes; quota-safe CI (0 image runs added).

**Scale/Scope**: 7 user stories, 53 FRs; 10 new api operations plus 1 changed (`createRun` brief field); 1 new Route Handler; 1 new Cosmos container, 1 new doc type in `tenants`; 3 audit actions; about 12 new web components under `components/campaign/voice/`; pilot scale about 50 tenants, at most 30 voice briefs per tenant per day.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Audio goes browser to `app/api/v1/voice-briefs/route.ts` (one new Route Handler: a streamed binary body with abort and retry needs a URL; transport-only `proxyToBackend`, same justified pattern as the 003 file `PUT`) to the api; every other voice call is a Server Action in `lib/actions/voice/` via `internalFetch`. Thin FastAPI router `api/v1/voice.py`; logic in `app/voice/`. No Speech or Foundry credential or token reaches the browser. Voice steps are bounded synchronous requests (transcribe at most 30 s, map at most 60 s), far below the 240 s ingress cap; they are not long work and use no run (see Complexity Tracking). | Pass (justified interpretation) |
| II | Tenancy From the Token | Tenant and user from `TenantContext`; drafts partitioned `/tenantId`; ids of other tenants or users return `NOT_FOUND`; mapping input built only from the caller tenant's products, kit and regulated data; product ids in model output validated against that list; admission checks `voiceBriefId` ownership; rate limits and daily caps per user and tenant; cross-tenant negative suite (FR-053). | Pass |
| III | Rules as Data, Code Before Models | Claims scan uses the 008 packs and lexicons unchanged (versioned, cited, `verified: false` advice label); limits, thresholds, formats, phrase list sources and consent version are `voice.yaml` data; deterministic screening runs before the model; BLOCKER findings stay non-overridable and MAJOR confirmations stay a 008 action (voice never confirms). | Pass |
| IV | Real Product Fidelity (Composite-Back) | Voice only fills the brief; product pixels still come from the chosen SKU through the unchanged 006 workflow. | Pass |
| V | Brand Guardian Order | No change to the Guardian or approval; runs from voice go through the same gates and seller approval. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Spoken prices and claims become brief fields validated by 006 and typeset by 009; halal display remains governed by certificates on file (voice cannot enable it without one). | Pass |
| VII | Anti AI-Slop by Construction | No free prompt box: the transcript is never sent to the image engine or the Art Director, only mapped to structured fields; not-usable requests (scene descriptions, real people) are dropped with a reason. UI Fluent 2 pure flat, mic icon from the existing icon set, no sparkle icons, gradients, glows or emoji icons. | Pass |
| VIII | Channel Packs Are the Output Contract | Channels proposed only from the 006 channel catalog (009 packs); defaults from the Brand Kit. | Pass |
| IX | Model and Cost Ceilings | Mapping on `chat` Luna `xhigh`, fallback Sol `high` via the 006 agent factory and startup policy guard; no Astra, no `max`. Voice costs 0 credits (under USD 0.01 per brief); actual speech seconds and tokens recorded in `usage_ledger`; the run started from the form keeps the 006 IDR estimate before start. | Pass |
| X | Observability and Auditability | `jr.voice.*` OTel spans with `jagarupa.tenant`, `jagarupa.voice_brief`, latency, deployment, fallback, usage, outcome (no transcript text); audit actions `voice.consent_granted`, `voice.consent_withdrawn`, `voice.input_blocked`; run audit record gains voice provenance (FR-036). Golden voice set (20 clips) complements the constitution X golden set. | Pass |
| XI | Security and Privacy (UU PDP) | Keyless Speech via `id-jr-api` (existing Cognitive Services User on `ai-jr-eus2-*`; dedicated resource gets Cognitive Services Speech User, local auth disabled); no new secrets. Audio never stored; transcript drafts 24 h TTL in Indonesia Central; processing in East US 2 disclosed in the versioned consent text and the 001 privacy notice; phone and email masked; G1 layer applied to transcripts; Speech data logging off. Demo: explicit allowlist extension, fictional sample clip, per-tenant daily cap. | Pass |
| XII | Bahasa First, i18n From Day One | All voice copy in `messages/{id,en}.json` (`voice.*`, `errors.VOICE_*`, consent text) from the first commit; Bahasa native casual register; spoken language follows the UI language and is switchable; mobile-first 64 px hold button, one-thumb reach. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen in Phase 1 (OpenAPI fragment, 5 schemas, 2 patches, error codes, config schema); PR contract, validator, screening, audio fixture and cross-tenant tests without Azure; live test and golden voice report on `dev` only; no mock mode; e2e adds no image run. | Pass |
| XIV | Writing Style: No Em Dashes | Spec, contracts, config, copy, consent text and code checked by the repo em dash check. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. Justified interpretations are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/015-voice-brief/
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, state machine, config
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements.md, privacy-safety-tenancy.md, voice-ux-resilience.md
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
contracts/
├── voice/{voice-brief.v1,brief-mapping.v1,voice-options.v1,voice-consent.v1,voice-config.v1}.schema.json, examples/
├── campaign/campaign-brief.v1.schema.json      # + 015 patch merged (voiceBriefId)
├── audit/audit-entry.v1.schema.json            # + 015 actions merged
└── openapi/api.snapshot.json                   # + 10 voice operations

services/api/
├── app/
│   ├── api/v1/voice.py                         # thin routes (options, consent, voice-briefs CRUD, transcript, mapping, confirmations)
│   ├── voice/
│   │   ├── models.py                           # pydantic: VoiceBrief, Screening, BriefMapping (strict), FieldState, Consent, VoiceConfig
│   │   ├── config.py                           # load + validate voice.yaml
│   │   ├── audio.py                            # in-memory decode (PyAV), duration, silence check, transcode to Ogg Opus 16 kHz mono
│   │   ├── speech_client.py                    # fast transcription REST, MI token, one retry, timeout, phrase list, masking
│   │   ├── phrase_list.py                      # tenant products, aliases, brand, occasions, marketplace terms (cap and dedupe)
│   │   ├── pii.py                              # phone and email masking
│   │   ├── screening.py                        # G1 + RulesHook.scan_text in parallel, blocklist-claim reclassification
│   │   ├── mapping.py                          # Brief agent call (006 agent factory), input builder, repair, fallback
│   │   ├── normalize.py                        # quote check, product allowlist, enums, amounts, dates (Asia/Jakarta)
│   │   ├── highlights.py                       # highlight rules, suggestions vs touched fields
│   │   ├── service.py                          # VoiceBriefService: create, get, current, accept transcript, map, confirm, discard
│   │   ├── consent.py                          # versioned consent, withdraw (deletes drafts), audit
│   │   ├── limits.py                           # in-flight, per-minute, daily caps, idempotency cache
│   │   ├── repository.py                       # voice_briefs docs, consent docs
│   │   └── telemetry.py                        # jr.voice.* spans, redaction
│   ├── rules/text_scan.py                      # RulesHook.scan_text: claims lexicons over free text with offsets
│   ├── campaign/hooks/rules.py                 # + scan_text protocol method (default: jr-brand-banned seed terms)
│   ├── guardrails/input_gate.py                # + blocklist_hits on the internal decision (additive)
│   ├── campaign/admission.py                   # + voiceBriefId check, provenance, mark used
│   └── core/errors.py                          # + VOICE_* codes
├── config/voice.yaml
├── scripts/golden_voice.py                     # operator golden voice report (SC-001 to SC-006)
└── tests/{contract,voice,tenancy}/, tests/live/test_voice_live.py

app/api/v1/voice-briefs/route.ts                # streamed POST proxy (only new Route Handler)
components/campaign/voice/                      # mic-button, recorder-sheet, level-meter, consent-sheet, permission-help,
                                                # transcript-review, transcript-highlight, mapping-progress, field-highlight,
                                                # suggestion-chip, not-usable-list, sample-clip-button, resume-banner
components/campaign/brief-form.tsx              # + voice entry, apply mapping, highlight gating of "Mulai"
lib/voice/{recorder,format,level}.ts            # MediaRecorder wrapper, mime selection, analyser
lib/hooks/use-voice-brief.ts                    # state machine (idle ... done, error)
lib/actions/voice/                              # options, consent, current, transcript, mapping, confirmations, discard
lib/demo/demo.config.ts                         # + voice allowlist entries
app/(seller)/app/settings/page.tsx              # + "Brief suara" section: consent status, withdraw
public/demo/voice-sample-id.webm                # fictional demo sentence (consented speaker)
messages/{id,en}.json                           # voice.*, errors.VOICE_*, privacy notice voice section
e2e/voice.spec.ts                               # merge-only: demo login, fake mic sample, flagged claim, filled form (0 image runs)

infra/
├── modules/ai/speech.bicep                     # optional SpeechServices account (flag)
├── modules/rbac/speech.bicep                   # Cognitive Services Speech User for id-jr-api (flag)
├── modules/app/cosmos.bicep                    # + container voice_briefs (defaultTtl 86400)
├── modules/app/containerapp.bicep              # + voice app settings
├── main.bicep, main.parameters.json            # + locationSpeech, deploySpeechDedicated, outputs AZURE_SPEECH_*
└── tools/check_conventions.py                  # + voice_briefs, optional spch-jr-*
docs: .agent/docs/{architecture,backend,azure-deployment,folder-structure}.md, docs/architecture/overall-flow.md (voice step), docs/deployment/00-conventions.md (Speech row)
```

**Structure Decision**: One new `voice` vertical slice in the api and a `voice` sub-folder of the existing campaign UI, following 001 to 014. The slice composes existing services through public interfaces (006 input gate, agent factory, admission; 008 rules resolution and lexicon evaluator; 003 library; 004 brand) and adds three small additive hooks: `RulesHook.scan_text`, `blocklist_hits` on the G1 decision, and the admission voice check. No new container app or run kind.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of I: one new Route Handler for the audio upload | A streamed binary body with abort, retry and progress needs a URL (003 precedent); it is transport-only via `proxyToBackend` | A Server Action would base64 or FormData the clip under the default action body limit, give no abort or progress, and hide failures on 4G |
| Justified interpretation of I: voice steps are synchronous requests, not background runs | Each step is bounded (30 s and 60 s server limits) far under the 240 s cap; a run would queue behind the tenant's active campaign run (001: 1 active run per tenant) and break the latency target | A `voice_brief` run kind with SSE adds queueing, events and restart recovery for work that takes seconds |
| New Cosmos container `voice_briefs` with default TTL | Drafts must expire after 24 h automatically (UU PDP minimal retention) and `runs` has no TTL | A cleanup job in the single api can miss deletions on restart; enabling TTL on `runs` would change 006 semantics |
| Optional dedicated Speech resource behind a flag | id-ID fast transcription on the shared East US 2 AIServices account is unverified (synthesis day 0) | Always deploying a dedicated resource adds cost and a role for no benefit if the shared account works |
| New api dependency `av` (PyAV with FFmpeg libs) | Server-side duration check and Safari MP4 to Ogg Opus conversion, in memory | Trusting client duration is unsafe; calling an external converter or storing audio violates FR-011 |
